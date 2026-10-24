"""`ij/Menus.java`, ported — the whole tree, per row, in ADR 0017's three tiers.

[Port Menus for real: IJ_Props.txt's 378 entries, and the scaffolding table
deleted](https://github.com/aseeber/PyFiji/issues/68). For nine tickets `ij1/menus.py`
opened with the word SCAFFOLDING and said *"do not cite this table as ij1 behaviour"*;
this file is what replaces the citation. Every assertion here is against one of two
committed measurements of the **running** Fiji —
`docs/wayfinder/command-inventory.tsv`, one row per `getItemCount()` index for all 1261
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
  * **This desktop.** `--ijpath C:\\Utility\\Fiji.app` against Fiji's own 1066, which
    **skips and says why** when the install is absent — `tools/fixture.py`'s rule, whose
    argument is that a green tick which measured nothing is worse than a skip.

    And a **third** state, which cost five tests before it was named
    ([#105](https://github.com/aseeber/PyFiji/issues/105)): an install that is *here* and
    has *moved* since the walk. Section 4b is that state, `tools/install_drift.py` is how it
    is read, and the tier-3 counts below carry it as a named per-row allowance rather than
    as a number somebody has to notice is one out.

WHAT IS NOT ASSERTED HERE, AND WHOSE TICKET IT IS
=================================================
The tree is **519 leaves of Fiji's 1066** with the team's preferences and no install, or
555 with the install — #68 built 418 of them and
[#70](https://github.com/aseeber/PyFiji/issues/70) added the rest: 85 `Help ▸ Examples`
rows, `Autorun Examples`, 15 `Open Recent` paths and 36 LUTs. Section 5 of this file is
#70's, and section 5b is the four gaps its mutation pass found.

What is left is a **residue of seven rows**, and section 8 is where that stopped being a
sentence in this docstring and became a ratchet. [#69](https://github.com/aseeber/PyFiji/issues/69)
built the 384 jar rows, [#71](https://github.com/aseeber/PyFiji/issues/71) the 103 bridge rows
— see `tests/test_bridge_rows.py`, which owns those and the derivation that checks them — and
[#72](https://github.com/aseeber/PyFiji/issues/72) the popup's 12. So what remains is seven rows
that turned out to be neither ij1's nor the bridge's: five from a `plugins.config` inside
`jars/`, `Plugins ▸ Install PlugIn...`, and `IJ_Prefs.txt`'s `plugin03`
([#76](https://github.com/aseeber/PyFiji/issues/76)). `tests/fiji_rows.py` builds a `MainWindow`
against this desktop's install for the tests that need a full submenu — it replayed the rows out
of the measurement until [#236](https://github.com/aseeber/PyFiji/issues/236) — and nothing here
pretends the residue is built.

**Section 8 asserts the converse of everything above** — every row Fiji shows, in Fiji's order,
with Fiji's separators, accelerators and checkbox states
([#74](https://github.com/aseeber/PyFiji/issues/74)). Until it existed, a PyFiji missing 800
rows passed every assertion in this file.

Two of #70's generators read a **directory**, so their rows are a property of the launch in a
way no earlier ticket's were: `docs/wayfinder/luts-listing.tsv` and
`docs/wayfinder/startup-macros.tsv` are the measured inputs, replayed into a temporary
directory where the rule needs a filename Fiji's own install has not got.
"""
from __future__ import annotations

import ast
import collections
import csv
import hashlib
import inspect
import io
import json
import ntpath
import pathlib
import sys
import textwrap
import zipfile

import pytest

from pyfiji.ij1 import (about_box, analyzer, avi_reader, avi_writer,
                        background_subtracter,
                        batch_converter, batch_measure,
                        batch_processor, benchmark, binary, binner, browser_launcher,
                        calibration_bar, calibrator, canvas_resizer, channel_arranger,
                        channel_splitter,
                        channels, circular_roi_maker,
                        clipboard, color_picker, color_thresholder,
                        composite_converter, coordinates,
                        command_finder, command_lister, commands, compiler,
                        contrast_adjuster, contrast_enhancer,
                        control_panel, convolver, edm,
                        distribution,
                        event_listener, executer, fft, fft_custom_filter, fft_filter,
                        fft_math,
                        file_info_virtual_stack, filler, filters, filters3d,
                        fitter, image_info, image_properties, roi_manager, screen_grabber,
                        images_to_stack, next_image_opener, shadows,
                        stack_inserter, stack_maker,
                        stack_writer, sync_windows, text_writer,
                        fractal_box_counter, frame_commands, gaussian_blur_3d, gel_analyzer,
                        grid, grouped_z_projector, histogram,
                        hyper_stack_maker, lut_viewer,
                        hyper_stack_converter, hyper_stack_reducer,
                        rgb_stack_converter,
                        hotkeys, image_math, imagej, imagej_updater, java_properties,
                        list_virtual_stack,
                        lut_applier, lut_editor,
                        line_graph_analyzer,
                        line_width_adjuster,
                        lut_loader, macro_installer, macro_runner, measurements_writer,
                        memory_monitor, menus,
                        montage_maker,
                        new_plugin, options, orthogonal_views, paste_controller,
                        plugin_installer, recorder,
                        overlay_commands, overlay_labels, particle_analyzer, prefs,
                        printer, profiler, projector, rank_filters, raw, resizer,
                        roi_defaults_dialog,
                        roi_enlarger, roi_scaler, roi_writer, rotator, salt_and_pepper,
                        scale_bar, scale_dialog, scaler, slicer, specify_roi, straightener,
                        simple_commands, stack_combiner, stack_editor, stack_labeler,
                        stack_plotter,
                        stack_reducer,
                        stack_reverser,
                        stack_statistics,
                        substack_maker,
                        surface_plotter,
                        text_file_reader, text_reader,
                        thread_lister, threshold_adjuster, thresholder, transformer,
                        translator, unsharp_mask,
                        window_organizer,
                        writer, xy_coordinates, xy_reader, xy_writer, z_axis_profiler,
                        zoom)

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

#: What the **jar scan** adds on top, [#69](https://github.com/aseeber/PyFiji/issues/69):
#: `Menus.installJarPlugins` over the install's own `plugins/`, plus the loose class files
#: `installUserPlugin` picks up out of the same walk.
#:
#: **386 is 384 + 2 and the two halves are worth keeping apart.** 384 is
#: `docs/wayfinder/jar-plugins.tsv`'s named config rows, which is
#: `command-inventory.tsv`'s jar column to the row; the 2 are
#: `plugins/wrmtrck/Stack_Deflicker.class` and `plugins/wrmtrck/wrMTrck_.class`, installed
#: by `install_user_plugin` rather than by any config line. The 14 config lines that declare
#: `"-"` are separators and `paths_and_labels` does not count them.
#:
#: **383 + 2 until #105**, and the reason it moved is the reason `drifted_rows` exists:
#: `TurboReg_-2.0.1.jar` was dropped into `plugins/` after the walk that measured these,
#: so every count here was one behind an install nobody had changed on purpose. Section 4b
#: has the mechanism; the short version is that a constant measured off somebody's
#: `plugins/` folder is a constant with an expiry date, and the tests below say so out loud
#: rather than reading PyFiji's own tree for the answer.
FIJI_JAR_ROWS = 386
FIJI_CONFIG_ROWS = 384
FIJI_LOOSE_CLASS_ROWS = 2

#: The `plugins.config` lines that declare `"-"` rather than a named row, so 398 lines
#: reconcile to 384 rows. Named because two tests count them — the tool's measurement in
#: section 5, and `menus.py`'s own line filter in section 8b.
FIJI_CONFIG_SEPARATORS = 14

#: The fixture install's own six, from the two `plugins.config`s #75 shaped for this scan.
#: `tools/ij_fixture.EXPECTED` counts **config lines**; this counts rows on screen, and the
#: difference is the `"-"` line, which is a leaf `paths_and_labels` does not return.
FIXTURE_JAR_ROWS = 6


def reference():
    """`command-inventory.tsv`, the menu bar only — 1261 rows including separators.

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


def shortcut_reference():
    """`Menus.getShortcuts()` as the inventory measured it — 57 entries, shifted at +200.

    The other table in that file is `getMacroShortcuts()`, which is one entry and a
    different key space, so the filter is what makes this the shortcut table rather than
    both. Two sections read it: the vendored floor's 54 in section 3, and #74's per-row
    accelerator comparison in section 8.
    """
    with open(WAYFINDER / "command-inventory-keys.tsv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["table"] == "shortcuts"]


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
    were counted over all 1066 rows *including the right-click popup's 12*, a surface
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

def test_the_38_trailing_spaces_survive_and_two_labels_carry_two():
    """Labels are primary keys, so a trimmed label is a command nothing can look up.

    Two end in **two** spaces — `File ▸ Export ▸ Image...  ` and `Table...  `, because
    `Image...` and `Image... ` are already taken by `File ▸ New` and `File ▸ Import`. Both
    are in a jar-added submenu, so they are #69's; the assertion here is that the
    reference has them and that nothing PyFiji builds has been trimmed.

    **36 became 37 in #105, and the arrival is the argument.** `TurboReg_-2.0.1.jar`'s config
    line spells its label `"TurboReg "` — a trailing space in a third party's file, on a row
    nobody here chose to add. So the count this test pins is not a property of ij1 or of
    Fiji's release; it is a property of whatever is in `plugins/` today, and the thing worth
    asserting is that the space **survives** each new one rather than that there are 37.
    """
    prefs.reset()
    # **37 over the menu bar and 38 over the whole tree** — the thirty-eighth is
    # `Spirals `, which the right-click popup repeats and `reference()` drops with it.
    measured = [r["label"] for r in reference()
                if r["kind"] not in ("submenu", "separator") and r["label"].endswith(" ")]
    assert len(measured) == 37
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
    # The anchor is the call at `add_menu_bar`'s own indent and NOT its citation: this assertion
    # used to name `# :262`, and [#182](https://github.com/aseeber/PyFiji/issues/182) moved every
    # citation in the method. A test that pins a source ordering should not go red because the
    # comment beside the line was corrected.
    call = "\n    install_plugins()"
    assert source.count(call) == 1
    assert source.index(call) < source.index('add_plug_in_item(file, "Quit"')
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
    """**Qt reads `&` as a mnemonic marker and AWT does not**, and one row of 1066 has one.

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
    assert len(shortcut_reference()) == 57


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

def drifted_rows():
    """Rows the install has that `command-inventory.tsv` was measured before ([#105]).

    [#105]: https://github.com/aseeber/PyFiji/issues/105

    **Every constant in this section is a property of somebody's `plugins/` folder**, and
    that folder is not under this repo's control. `TurboReg_-2.0.1.jar` arrived after the
    walk, and the five tests that read these counts went red saying `923 == 922` and
    *"1 row PyFiji shows with a label no Fiji menu has"* — which names PyFiji for a row
    **Fiji's bar has and the measurement has not**. The exact opposite fault, and nothing in
    the output could tell them apart.

    So the counts below carry the drift as an allowance, and it is a narrow one:
    `tools/install_drift.py` reads the install's own `plugins.config` lines and `luts/`
    against the *measurement's* own `jar` column, so **neither side is PyFiji's tree**. A row
    PyFiji invents appears in neither and still fails; a row PyFiji fails to build makes the
    count short and still fails. What it absorbs is one thing only — a plugin arriving after
    the walk — and `test_the_committed_measurement_is_this_installs`, one test below, is
    where that fact is stated instead of silently spent.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    return install_drift.drift(str(FIJI_APP))


def test_this_desktops_own_install_adds_its_36_luts_and_nothing_else():
    """`--ijpath C:\\Utility\\Fiji.app` against the tree, tier 3.

    **The install now moves the count twice**, and the two moves are different mechanisms
    that this one test keeps together because they come out of one launch. `addLuts` adds
    36 `.lut` files in `File.list()`'s order, because its `Arrays.sort` is guarded by
    `IJ.isLinux() || IJ.isMacOSX()` (`Menus.java:500-501`) — #70's. `installJarPlugins` and
    `installUserPlugin` add 386 more out of the same `plugins/` tree — #69's. `IJ_Props.txt`
    still comes from the wheel, because Fiji keeps it inside `ij-1.54p.jar` and not loose
    beside it, so rung 1 finds nothing.

    **The two folder scans disagree about sorting and the test asserts both**, which is the
    single most surprising thing #69 found: `addLuts` reads an unsorted listing and
    `getPlugins` reads a sorted one, because `ij1-patcher` rewrites the `File.list()` call
    inside the second and not the first. See
    `test_the_jar_order_is_fijis_sort_and_not_the_filesystems`.

    Through #68 this test asserted the count did **not** change, which was the whole point
    of it: saying out loud what pointing PyFiji at a real Fiji bought. It now says which 36
    rows, and `test_the_measured_lut_listing_is_this_machines_directory_order` is where the
    labels themselves are asserted against the reference.

    Skips and says why when the install is absent, which is `tools/fixture.py`'s rule — and
    carries `drifted_rows()` for the third state, an install that is here and has moved. The
    arithmetic identity beside it is over **constants only**, so no allowance can reach it.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6 needs the "
                    f"running Fiji this project is measured against")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    gained = drifted_rows().gained
    assert prefs.properties_path() is None, "Fiji keeps IJ_Props.txt inside ij.jar"
    assert (len(paths_and_labels())
            == BARE_LEAVES + FIJI_LUT_ROWS + FIJI_JAR_ROWS + len(gained)), (
        f"{len(gained)} row(s) arrived after the walk that measured these counts: "
        f"{[r.label for r in gained]}")
    assert FIJI_JAR_ROWS == FIJI_CONFIG_ROWS + FIJI_LOOSE_CLASS_ROWS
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

    **The `plugins/` half is live as of #69**, so the fixture's three jars now earn the
    description #75 wrote for them: two `plugins.config`s taking all three arms of
    `installJarPlugin`, and `Fixture_Gamma-0.3.jar` reaching `installJarPlugins`'
    `if (is==null) continue` — which needs *both* no config **and** no class that
    `autoGenerateConfigFile` would accept, a second condition #75's table did not name
    because it read `getConfigurationFile` as returning null rather than falling through.

    **One of #75's claims does not survive the build**, and it is recorded here rather than
    quietly fixed: the bare `"Label", class` line was described as landing *"in the jar's
    own submenu"*, and it lands in `Plugins` itself. `getSubmenuName` needs the jar to be
    one directory **below** `plugins/`, and all three fixture jars are in `plugins/` — so
    the arm returns `None` and the row goes to the Plugins menu. That arm is still the only
    one that sets `addSorted`, which makes it the more interesting half of the two and the
    reason `add_item`'s `addItemSorted` branch has a caller at all.
    """
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-fixture")
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    # Building the bar is what runs `setupPluginsAndMacrosPaths` (`Menus.java:109`), so the
    # three paths do not exist until something asks for the tree.
    assert (len(paths_and_labels())
            == BARE_LEAVES + FIXTURE_LUT_ROWS + FIXTURE_JAR_ROWS)
    assert menus.menu_rows("Image > Lookup Tables")[15:] == [
        "-", "fixture invert", "Fixture Ramp"]
    assert menus.plugins_path() is not None
    assert menus.macros_path() is not None
    assert prefs.properties_path() is None
    prefs.reset()

# ===========================================================================
# 4b. The third state: an install that is here and has moved (#105)
# ===========================================================================

def test_the_committed_measurement_is_this_installs():
    """The one test whose job is to *say* the measurement has gone stale, and name the rows.

    **This is #105's fix, and the shape of it is the finding.** Five tests failed because a
    plugin arrived after the walk, and every one of them phrased it as PyFiji's fault —
    `923 == 922`, *"a label no Fiji menu has"* — because the stale measurement was the only
    reference any of them had. The counts above now carry the drift as a named allowance, so
    they stay green through an install nobody meant to change; this test is what stops that
    from being a silence. One failure, in the one place that can ask for the one action.

    So the message matters more than the assertion: it names every drifted row, which
    direction it drifted, the jar or `.lut` that carries it, and the command to re-measure.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — there is nothing to compare the "
                    f"committed measurement against")
    drift = drifted_rows()
    assert not drift, (
        "the committed measurement is no longer this install's:\n"
        + "\n".join(drift.report())
        + f"\n\nNothing here is PyFiji's doing — see `python tools/install_drift.py "
          f"--ijpath {FIJI_APP}`, which prints the re-measurement recipe.")


def test_the_drift_check_reads_two_sources_and_neither_is_pyfijis_tree(tmp_path):
    """A **planted** drift, because a check that is green because it never fires is no check.

    `docs/agents/measuring.md`'s rule for the redaction sweep, applied one tool over: the
    live run above passes by finding nothing, which is indistinguishable from a derivation
    that cannot find anything. So this plants the drift #105 actually had — the committed
    `command-inventory.tsv` with `TurboReg_-2.0.1.jar`'s row struck out of it — and requires
    that exact row back, with its **trailing space**, since ij1 disambiguates on nothing else.

    The reverse direction is planted too. A caller that only ever checked `gained` would read
    a *removed* plugin as agreement, and a removal is the one drift no re-measurement recipe
    fixes by itself.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — a planted drift still needs a real "
                    f"install on the other side of the comparison")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    committed = (WAYFINDER / "command-inventory.tsv").read_text(encoding="utf-8")
    struck = "".join(line for line in committed.splitlines(True)
                     if "TurboReg_-2.0.1.jar" not in line)
    assert len(struck.splitlines()) == len(committed.splitlines()) - 1
    planted = tmp_path / "command-inventory.tsv"
    planted.write_text(struck, encoding="utf-8")

    gained = install_drift.drift(str(FIJI_APP), inventory=str(planted)).gained
    assert [(r.where, r.source, r.label) for r in gained] == [
        ("jar", "TurboReg_-2.0.1.jar", "TurboReg ")]

    # The other direction, from the same file: a LUT the measurement recorded and `luts/`
    # no longer has. Its label is the manifest's own, because the manifest measured it.
    listing = tmp_path / "luts-listing.tsv"
    listing.write_text((WAYFINDER / "luts-listing.tsv").read_text(encoding="utf-8")
                       + "Departed_Ramp.lut\tDeparted Ramp\n", encoding="utf-8")
    lost = install_drift.drift(str(FIJI_APP), listing=str(listing)).lost
    assert [(r.where, r.source, r.label) for r in lost] == [
        ("lut", "Departed_Ramp.lut", "Departed Ramp")]


def test_a_planted_drift_is_attributed_to_the_submenu_it_landed_in(tmp_path):
    """`submenu_drift`, the per-submenu form [#236](https://github.com/aseeber/PyFiji/issues/236)
    needed and `drift()` could not give it.

    Three modules assert one submenu each against a `MainWindow` build, so a plugin arriving
    after the walk has to fail in the submenu it landed in **and nowhere else** — otherwise
    the allowance is a licence over the whole bar. `Row` carries no menu path, which is why
    this is a second derivation rather than a filter over the first.

    Both directions are planted in a copy of the inventory, never in the team's install:
    striking a row's line makes the install look like it gained one, and adding a line for a
    jar nothing on disk carries makes it look like it lost one. The live side is the real
    `plugins/`, so a derivation that could not read a config at all would report every row
    of every submenu as lost and fail the first assertion here.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — a planted drift still needs a real "
                    f"install on the other side of the comparison")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    committed = (WAYFINDER / "command-inventory.tsv").read_text(encoding="utf-8")
    struck = "".join(line for line in committed.splitlines(True)
                     if "Malaria Sporozoites (9.2MB)" not in line)
    assert len(struck.splitlines()) == len(committed.splitlines()) - 1
    planted = tmp_path / "command-inventory.tsv"
    planted.write_text(struck, encoding="utf-8")

    drift = install_drift.submenu_drift(str(FIJI_APP), "File > Open Samples",
                                        inventory=str(planted))
    assert [(r.where, r.source, r.label) for r in drift.gained] == [
        ("jar", "Samples_-2.0.3.jar", "Malaria Sporozoites (9.2MB)")]
    assert drift.lost == ()
    # And it is the one submenu's, which is the whole point of the second derivation.
    for other in ("File > Import", "Image > Stacks"):
        assert not install_drift.submenu_drift(str(FIJI_APP), other,
                                               inventory=str(planted)), other

    # The other direction: a row the measurement attributes to a jar this install has not.
    header = committed.splitlines()[0].split("\t")
    row = dict.fromkeys(header, "")
    row.update({"menu": "File", "path": "File > Import > Departed Reader...", "idx": "99",
                "depth": "2", "label": "Departed Reader...", "kind": "item",
                "generator": "jar", "jar": "<fiji>/plugins/Departed_-1.0.0.jar"})
    lost_plant = tmp_path / "inventory-lost.tsv"
    lost_plant.write_text(committed + "\t".join(row[c] for c in header) + "\n",
                          encoding="utf-8")
    drift = install_drift.submenu_drift(str(FIJI_APP), "File > Import",
                                        inventory=str(lost_plant))
    assert [(r.where, r.source, r.label) for r in drift.lost] == [
        ("jar", "Departed_-1.0.0.jar", "Departed Reader...")]
    assert drift.gained == ()


def test_the_drift_check_reads_the_annotation_index_as_its_third_source(tmp_path):
    """The mechanism whose absence cost three weeks, driven in **both** directions (#199).

    `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` went into `plugins/` on 2026-08-01 and carries no
    `plugins.config`, so the jar half above is blind to it and `--check --ijpath` was green
    every day for three weeks ([#170](https://github.com/aseeber/PyFiji/issues/170)). Its
    rows come from `META-INF/json/org.scijava.plugin.Plugin`, and `install_drift` now reads
    it through `tools/scijava_index.py`.

    **Neither direction touches the team's install.** The loss is planted in a *copy* of
    the inventory, exactly as the LUT loss above is; the gain is a **synthetic** install
    this test builds, because the alternative — shelving a jar out of
    `C:\\Utility\\Fiji.app` and putting it back — mutates somebody else's Fiji and leaves
    it broken if the test fails halfway. ADR 0017 §6's tier 2.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift
    import scijava_index

    # --- the LOSS: the measurement has a command: row nothing on the class path declares.
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — a planted drift still needs a real "
                    f"install on the other side of the comparison")
    committed = (WAYFINDER / "command-inventory.tsv").read_text(encoding="utf-8")
    header = committed.splitlines()[0].split("\t")
    row = dict.fromkeys(header, "")
    row.update({"menu": "Plugins", "path": "Plugins > Departed > Shelved Row", "idx": "99",
                "depth": "2", "label": "Shelved Row", "kind": "item",
                "generator": "scijava", "entry": "command:org.departed.ShelvedCommand"})
    planted = tmp_path / "command-inventory.tsv"
    planted.write_text(committed + "\t".join(row[c] for c in header) + "\n",
                       encoding="utf-8")
    lost = install_drift.drift(str(FIJI_APP), inventory=str(planted)).lost
    # the class stands in for the jar, because the measurement has no jar for a bridge row
    assert [(r.where, r.source, r.label) for r in lost] == [
        ("index", "org.departed.ShelvedCommand", "Plugins > Departed > Shelved Row")]

    # --- the GAIN: a synthetic install whose plugins/ jar registers ONLY via the index.
    app = tmp_path / "fixture"
    (app / "plugins").mkdir(parents=True)
    (app / "jars").mkdir()
    with zipfile.ZipFile(app / "plugins" / "Fabricated_-1.0.0.jar", "w") as z:
        z.writestr(scijava_index.INDEX_KEY, "\n".join([
            json.dumps({"class": "org.fabricated.Flat",
                        "values": {"menuPath": "Plugins > Fabricated >  Flat Row..."}}),
            json.dumps({"class": "org.fabricated.Array",
                        "values": {"menu": [{"label": "Plugins"}, {"label": "Fabricated"},
                                            {"label": "Array Row"}]}})]))
    assert not (app / "plugins" / "Fabricated_-1.0.0.jar").with_suffix(".config").exists()
    empty_inv = tmp_path / "inventory-empty.tsv"
    empty_inv.write_text(committed.splitlines(True)[0], encoding="utf-8")
    empty_luts = tmp_path / "luts-empty.tsv"
    empty_luts.write_text("filename\tlabel\n", encoding="utf-8")
    gained = install_drift.drift(str(app), inventory=str(empty_inv),
                                 listing=str(empty_luts)).gained
    # both annotation spellings, and the flat one's stray double space trimmed by MenuPath's
    # own rule rather than by anything this comparison invents.
    assert [(r.where, r.source, r.label) for r in gained] == [
        ("index", "Fabricated_-1.0.0.jar", "Plugins > Fabricated > Array Row"),
        ("index", "Fabricated_-1.0.0.jar", "Plugins > Fabricated > Flat Row...")]


def test_the_index_mechanism_is_scoped_to_plugins_and_the_reason_is_measured():
    """168 phantom gains is what an unscoped diff costs, so the scope is a measurement.

    The index declares 220 classes across `jars/` + `plugins/` and only 52 are bridge rows:
    81 sit at a path ij1's own row already owns and 87 are suppressed. Over `plugins/`
    alone — the directory `live_jar_rows` already scopes to — the population is exact.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the index ships inside the install")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift
    import scijava_index

    declared = scijava_index.menu_paths(str(FIJI_APP))
    measured = install_drift.measured_index_rows()
    assert len(declared) == 220 and len(measured) == 52
    assert len(set(declared) - set(measured)) == 168, "what the scope exists to exclude"

    scoped = install_drift.live_index_rows(str(FIJI_APP))
    assert len(scoped) == 15
    assert set(scoped) <= set(measured), "every class plugins/ declares is a measured row"
    # and the loss question is asked of the whole class path, because the measurement has
    # no jar for these rows -- the `jar` column is empty for all 52.
    assert set(measured) <= set(install_drift.index_declares(str(FIJI_APP)))
    with io.open(WAYFINDER / "command-inventory.tsv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["entry"].startswith("command:")]
    assert {r["jar"] for r in rows} == {""}, "the empty column that forces the asymmetry"


def test_the_drift_checks_own_lut_rule_is_the_measured_one():
    """`install_drift.lut_label` against all 36 measured labels, both sides of the guard.

    A *gained* `.lut` has no measured label, so the drift check has to draw one — and it
    transcribes `Menus.java:505-508` itself rather than importing `pyfiji.ij1.menus`, so that
    no half of the comparison is the subject under test. A private transcription is a
    transcription that can rot, and `luts-listing.tsv` is 36 rows of exactly the evidence
    that would catch it: the `contains("_") && !contains(" ")` guard has real specimens on
    both arms in this directory.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    listing = lut_listing()
    assert [install_drift.lut_label(name) for name, _ in listing] == [
        label for _, label in listing]
    assert any("_" in name and " " not in name[:-4] for name, _ in listing), (
        "no specimen takes the replace arm, so the assertion above is not testing the guard")
    assert any(" " in name for name, _ in listing), "no specimen takes the other arm"


def test_the_drift_check_ignores_the_six_jars_that_contribute_no_row():
    """Both sides count **contributing** jars, and that is not a detail.

    Five of the install's jars carry no `plugins.config` and
    `TrakEM2_Archipelago-2.0.4.jar` carries one that is entirely comment, so all six are in
    `plugins/` and put no row on the bar. A derivation that compared the raw `plugins/`
    listing against the measurement's `jar` column would report those six as gained on every
    single run — six phantom rows of allowance, permanently, which is exactly the loophole
    an allowance must not have.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import install_drift

    live = install_drift.live_jar_rows(str(FIJI_APP))
    on_disk = {r["jar"] for r in jar_listing() if r["kind"] == "listing"}
    assert len(on_disk) - len(live) == 6
    assert set(live) < on_disk
    # And no separator reaches it, for the same reason in the other column: a `"-"` line is a
    # row on the bar that the measurement writes with an **empty** `jar`, so counting the
    # fourteen of them here would be fourteen more phantom gains.
    assert all(label != "-" for labels in live.values() for label in labels)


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
    (`Editor.java:960-966`) and returns false for anything else — so a row whose action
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
    """`MacroInstaller.addShortcut`, `MacroInstaller.java:336-383` — and **the bracket is not
    stripped.**

    Every props row loses its `[j]` before the label is keyed (`Menus.java:529-537`); a
    macro's does not, which is why `Save As JPEG... [j]` is the whole label in
    `docs/wayfinder/command-inventory.tsv`. And a **one-character** shortcut goes into
    `Menus.getMacroShortcuts()` rather than `getShortcuts()`, *"to avoid conflicts with
    ImageJ menu shortcuts"* (`:360-364`) — so `[j]` here and `Ctrl+J` on
    `Plugins ▸ Macros ▸ Interactive Interpreter...` coexist, and both are measured.

    The two spans read `:355-401` and `:369-370` until
    [#320](https://github.com/aseeber/PyFiji/issues/320), which is 19 lines off at the first
    and lands on the numeric-keypad arm at the second. No oracle could see either: both were
    written bare, and `tools/range_citations.py` reads a range only where a `<Class>.java:`
    anchor is written beside it — which is why the first one now carries the file.
    `ij1/macro_installer.add_shortcut`'s own five citations were checked against the pinned
    tree at the same time and every one of them was already right, so this was the test's
    numbering and not the module's.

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
    from pyfiji.ij1.shortfall import NotTranscribed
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
    from pyfiji.ij1.shortfall import NotTranscribed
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
    """`Editor.openExample`'s guard, `Editor.java:960-966`, and **all of it.**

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


# -- 6. #69: the jar scan, the config grammar, and Fiji's sort -----------------------
#
# `docs/wayfinder/jar-plugins.tsv` is the committed input for everything in this section.
# It is a *listing* rather than the jars: 60 MB of third-party bytes are not ours to
# redistribute, ADR 0017 reads them live, and three rules cannot be asserted without some
# committed evidence — the sort, the all-comment config, and the 397/383/14 reconciliation.


def jar_listing():
    """`docs/wayfinder/jar-plugins.tsv`, as rows of the three kinds it holds."""
    path = (pathlib.Path(__file__).resolve().parent.parent
            / "docs" / "wayfinder" / "jar-plugins.tsv")
    rows = [line.rstrip("\n").split("\t")
            for line in path.read_text(encoding="utf-8").splitlines()]
    assert rows[0] == ["kind", "jar", "arm", "menu", "label", "class"]
    return [dict(zip(rows[0], r)) for r in rows[1:]]


def test_the_measured_jar_listing_reconciles_398_lines_to_384_rows():
    """The four counts this ticket's row total rests on, read off the reference.

    398 config lines survive `s.length()>=3 && !s.startsWith("#")`; 14 of them declare
    `"-"`; 384 are named rows, which is `command-inventory.tsv`'s jar column **to the row**;
    and 94 jars contribute at least one, against 95 that carry a config at all.

    **397 → 398 and 383 → 384 in #105**, when `TurboReg_-2.0.1.jar` arrived. Every number in
    this docstring is a fact about a folder this repo does not own, which is why
    `docs/wayfinder/jar-plugins.tsv` is regenerated beside the walk and
    `test_the_committed_measurement_is_this_installs` watches the pair.

    **The last pair is the finding.** `TrakEM2_Archipelago-2.0.4.jar` ships a
    `plugins.config` that is a GPL header: every line begins with `#` bar the blank ones,
    which are shorter than three characters. So `getConfigurationFile` returns a stream —
    `installJarPlugins`' `if (is==null) continue` is **not** taken — and the filter drops
    all of it. *"94 jars carry a config"* and *"94 jars contribute rows"* were never the
    same claim and the oracle counted the second.
    """
    rows = jar_listing()
    entries = [r for r in rows if r["kind"] == "entry"]
    seps = [r for r in entries if r["label"] == "-"]
    assert len([r for r in rows if r["kind"] == "listing"]) == 100
    assert len([r for r in rows if r["kind"] == "no-config"]) == 5
    assert len([r for r in rows if r["kind"] == "empty-config"]) == 1
    assert len(entries) == 398
    assert len(seps) == FIJI_CONFIG_SEPARATORS
    assert len(entries) - len(seps) == FIJI_CONFIG_ROWS
    assert len({r["jar"] for r in entries}) == 94


def test_the_five_config_less_jars_synthesise_nothing():
    """`getConfigurationFile` falls through to `autoGenerateConfigFile` — and it yields
    nothing for all five, which is why `:742`'s `continue` is reachable at all.

    **This is the ticket's "6 jars with no `plugins.config`" question, and the answer was in
    ij1's source rather than in the install.** A jar without one does not contribute
    nothing by default: ij1 *manufactures* a config from the jar's own `_`-bearing class
    names. Four of the five are `-STUB` jars and the fifth is `bigdataviewer_fiji`, whose
    classes all fail the underscore rule — so the `continue` is taken five times, and it is
    taken for a reason two steps further down than the ticket assumed.

    Asserted against the install rather than the listing, because the listing records
    *that* they yielded nothing and only the jars can say why.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    without = [j for j in menus._jar_files
               if menus.get_configuration_file(j) is None]
    assert len(without) == 5
    for jar in without:
        assert menus.auto_generate_config_file(jar) is None
    prefs.reset()


def test_the_jar_order_is_fijis_sort_and_not_the_filesystems():
    """**The order question, and the answer is neither of the two the ticket offered.**

    ij1 does not sort `plugins/` and the filesystem's own collation is not what Fiji shows.
    `ij1-patcher` rewrites the call site:

        net.imagej.patcher.LegacyExtensions.addExtraPlugins:
          replaceCallInMethod(ij.Menus,
            "public static synchronized java.lang.String[] getPlugins()",
            java.io.File, "list",
            "$_ = $proceed($$); if ($_ != null) java.util.Arrays.sort($_);")

    read off the bytecode of `jars/ij1-patcher-1.2.6.jar`.

    The two orders are distinguishable and this test is the distinguishing measurement.
    `File.list()` on this NTFS volume is case-**insensitive**, so
    `bigdataviewer_fiji-6.2.4.jar` comes back tenth; `String.compareTo` puts it after every
    capitalised name. The reference commits the filesystem's order as its `listing` rows and
    the build produces the sorted one, so a transcription that dropped the sort fails here
    rather than in a pixel count somebody has to notice.

    **And it is the opposite resolution to `addLuts`**, three hundred lines away in the same
    file, where ij1's own `Arrays.sort` is guarded off on Windows and the filesystem's
    collation only *looks* sorted. Two folder scans, two answers, neither inferable from the
    other — `CONTEXT.md`'s sixteenth caution wants both written down.

    **The sort is asserted over the whole live listing and the set equality is not**, which
    is the #105 split: `built` is this install right now and `filesystem` is the committed
    manifest, so a jar that arrived after the manifest belongs in the first claim and not in
    the second. It is subtracted by name, so a jar going *missing* still fails.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    built = [pathlib.PurePath(j).name for j in menus._jar_files]
    filesystem = [r["jar"] for r in jar_listing() if r["kind"] == "listing"]
    gained = {r.source for r in drifted_rows().gained if r.where == "jar"}
    assert built == sorted(built), "the patched File.list() sorts by String.compareTo"
    assert built != filesystem, (
        "the filesystem's order and String.compareTo's differ on this install — if they "
        "stop differing this test has stopped testing anything")
    assert sorted(j for j in built if j not in gained) == sorted(filesystem), (
        f"same {len(filesystem)} jars, different order — with {sorted(gained)} arrived "
        f"after the manifest")
    prefs.reset()


def test_bio_formats_rows_are_last_in_import_because_of_that_sort():
    """The one submenu where the sort is visible without counting, and Fiji's own
    measurement agrees.

    `bio-formats_plugins-7.0.0.jar` is tenth-ish in the filesystem's listing and 74th under
    `String.compareTo`, so its three `File ▸ Import` rows come **first** unsorted and
    **last** sorted. `command-inventory.tsv` puts them at idx 46-48, after `Vaa3d...` at 44
    and after a separator at 45 — which is the sorted answer.

    So this asserts the consequence rather than the mechanism, and it is the check that
    would have caught the bug had the sort been left out: the count would have been right
    and the order wrong.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    rows = [item.label for item in menus.find_menu("File > Import").items]
    assert rows[-3:] == ["Bio-Formats", "Bio-Formats (Remote)", "Bio-Formats (Windowless)"]
    assert rows.index("Movie (FFMPEG)...") < rows.index("Bio-Formats")
    prefs.reset()


def test_every_config_row_lands_where_fijis_own_measurement_puts_it():
    """The whole point of the ticket, asserted per row rather than per count.

    Every one of the 383 named config rows is on PyFiji's bar, at the path
    `command-inventory.tsv` measured it at, in the same order within its submenu. That file
    is the running Fiji's own answer, taken through `Menus.getJarFileForMenuEntry` — so this
    is not *"the parse agrees with itself"* but *"the parse agrees with Fiji"*.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    measured = [row for row in reference()
                if row["jar"] and row["menu"] != "<popup>"]
    assert len(measured) == FIJI_CONFIG_ROWS
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    ours = {path for path, item in menus.menu_bar().leaves()
            if not isinstance(item, menus.Menu)}
    missing = [row["path"] for row in measured if row["path"] not in ours]
    assert missing == []
    prefs.reset()


def test_the_jar_oracle_answers_for_385_entries_and_one_is_a_separator():
    """`menuEntry2jarFile` holds 385 keys where the bar holds 384 jar rows, and the extra
    key is `"-"`.

    A separator's `menuEntry` is a `menuEntry` like any other, so all 14 `"-"` lines write
    the same key and the last jar to declare one wins. That is why `getJarFileForMenuEntry`
    can be asked about a separator and answer — and why *"the oracle names 384 rows"* and
    *"the table has 385 keys"* are both true.

    The drift allowance counts **distinct** gained labels, because the table is keyed by
    label. A gained label that collided with a key already in it would leave this one short
    and fail — correctly: a jar overwriting another jar's row is a fact about the install's
    contents, not a measurement going stale.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    menus.menu_bar()
    gained = {r.label for r in drifted_rows().gained if r.where == "jar"}
    assert len(menus._menu_entry_to_jar_file) == FIJI_CONFIG_ROWS + 1 + len(gained)
    assert menus.get_jar_file_for_menu_entry("-") is not None
    assert menus.get_jar_file_for_menu_entry("Bio-Formats").endswith(
        "bio-formats_plugins-7.0.0.jar")
    prefs.reset()


def test_the_three_config_arms_take_215_5_and_178_lines():
    """The routing, counted off the reference — and the middle arm is the only sorted one.

    215 lines name their submenu (`Plugins>Name, …`), 178 name a full menu path, and **5**
    name nothing at all. Only that third group sets `addSorted`, so exactly five of the 384
    rows are inserted alphabetically and 379 are appended. A transcription that hoisted the
    flag out of `installJarPlugin` would sort rows after the first sorted line, which is 379
    rows in the wrong order and no count moved.

    **The fifth is `TurboReg `, and which arm it took is the whole reason #105 was cheap.**
    `Plugins, "TurboReg ", TurboReg_` names no path, so it is inserted *alphabetically* into
    `Plugins` — landing between `Transform` and `Utilities`, exactly where the live `HMENU`
    reports it. Had it been appended, the row would have been at the end of `Plugins` and the
    45 index paths in `docs/wayfinder/menu-geometry.tsv` past `Transform` would all have been
    measured under their neighbour's name.
    """
    entries = [r for r in jar_listing() if r["kind"] == "entry"]
    arms = collections.Counter(r["arm"] for r in entries)
    assert dict(arms) == {"1": 215, "3": 178, "2": 5}
    sorted_arm = [r["label"] for r in entries if r["arm"] == "2"]
    assert "TurboReg " in sorted_arm, "the trailing space is ij1's disambiguator, not a typo"


def test_a_pathless_config_line_lands_in_the_plugins_menu_sorted():
    """`installJarPlugin`'s middle arm, end to end on the fixture.

    `Fixture_Beta`'s bare `"Beta Loose", …` line has no menu path, so `getSubmenuName` is
    asked and returns `None` — the jar is in `plugins/` itself, not one directory below it —
    and the row goes to the Plugins menu through `addItemSorted` at `userPluginsIndex`.

    **That makes it the row that proves `addSorted` works**, and the reason it is worth its
    own test is that the sorted and appended answers differ: appended would put it last.
    """
    fixture = (pathlib.Path(__file__).resolve().parent.parent
               / "docs" / "wayfinder" / "ij-fixture")
    prefs.reset()
    prefs.set_home_dir(str(fixture))
    menus.reset_menu_bar()
    plugins = [item.label for item in menus.find_menu("Plugins").items]
    assert "Beta Loose" in plugins
    assert plugins[-1] != "Beta Loose", (
        "a sorted insert, not an append — `Fixture Alpha` sorts after it")
    prefs.reset()


def test_get_submenu_name_returns_none_for_a_jar_in_plugins_itself():
    """`getSubmenuName`'s `length() - 1`, which keeps the leading separator.

    A jar directly inside `plugins/` becomes `\\Foo_.jar`; the first `lastIndexOf` finds
    that separator, `name` becomes `""`, the second is -1 and the method returns `None`.
    Strip one character more and it would still return `None` on this input for a different
    reason — so the coincidence is kept rather than tidied, and this test is what says the
    two are not interchangeable: a jar one level down must get its directory's name.
    """
    prefs.reset()
    prefs.set_home_dir("F:/PyFiji/docs/wayfinder/ij-fixture")
    menus.setup_plugins_and_macros_paths()
    plugins = menus.plugins_path()
    assert menus.get_submenu_name(plugins + "Fixture_Alpha-0.1.jar") is None
    assert menus.get_submenu_name(plugins + "sub" + ntpath.sep + "Fixture_Alpha-0.1.jar") == "sub"
    prefs.reset()


def test_the_config_grammar_needs_three_characters_and_no_leading_hash():
    """`:749`'s filter, run rather than restated — on a jar written here.

    `s.length()>=3 && !s.startsWith("#")` is **not** a blank-line test: it drops a bare `#`,
    it drops any *two-character* line, and the shortest line that can mean anything is
    `"-"`, which is exactly three.

    **The `>= 3` half turns out to be unfalsifiable, and that is the finding.** Relaxing it
    to `>= 1` changes no answer, on this jar or anywhere: a line that produces a row needs a
    quote *and* a comma, and the shortest such line is `"",` at three characters. So a
    one- or two-character line reaches `installJarPlugin`, fails `firstQuote==-1` or
    `parse_plugin_item`'s `lastIndexOf(',')`, and adds nothing — the floor cannot decide it.
    It joins `install_jar_plugin`'s third `addSorted = false` and
    `auto_generate_config_file`'s `indexOf("_")>0` as a line ij1 spells and does not need
    (`CONTEXT.md`'s thirty-ninth caution), and it is the same shape as `addLuts`'
    `contains("_") && !contains(" ")` being unfalsifiable on Fiji's own 36 filenames.

    So what this test asserts is the half that *is* falsifiable — `!startsWith("#")` — plus
    the routing that decides where a kept line lands. It hands `install_jar_plugins` a jar
    whose config has a real row, a separator, a two-character line and two comment lines,
    and counts what arrives.
    """
    import zipfile
    path = pathlib.Path(__file__).resolve().parent.parent / "build" / "t69grammar.jar"
    path.parent.mkdir(exist_ok=True)
    config = "\n".join([
        'Plugins>Grammar, "Kept", pkg.Kept_',   # a real row
        "ab",                                    # two characters — dropped by the floor
        "#",                                     # one character and a comment
        "# a comment line",                      # a comment
        'Plugins>Grammar, "-", -',               # a separator, on the same submenu
    ]) + "\n"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("plugins.config", config)
    prefs.reset()
    prefs.set_home_dir("F:/PyFiji/docs/wayfinder/ij-fixture")
    menus.reset_menu_bar()
    menus.menu_bar()
    menus._jar_files = [str(path)]
    before = len(menus.get_commands())
    menus.install_jar_plugins()
    assert len(menus.get_commands()) == before + 1, (
        "one row, not four: `ab` is two characters and the two `#` lines are comments")
    assert menus.get_commands()["Kept"] == "pkg.Kept_"
    grammar = menus.find_menu("Plugins > Grammar")
    assert [item.label for item in grammar.items] == ["Kept", "-"]
    path.unlink()
    prefs.reset()


def test_auto_generate_config_file_writes_a_line_per_underscored_class():
    """`autoGenerateConfigFile`'s synthesis, on a zip built here.

    Nothing in the install exercises it — all five config-less jars yield `None` — so the
    only way to assert the four underscore tests and the lowercase-package filter is to hand
    it a zip with one class of each shape. That is the same argument #75 made for the
    fixture install, one level smaller: a rule with no input on this machine still has to be
    right on somebody else's.
    """
    import zipfile
    path = pathlib.Path(__file__).resolve().parent.parent / "build" / "t69.jar"
    path.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Top_Level.class", b"")            # taken
        z.writestr("Pkg/Sub_Class.class", b"")        # taken, path becomes a submenu
        z.writestr("NoUnderscore.class", b"")         # indexOf("_") > 0 fails
        z.writestr("_Leading.class", b"")             # startsWith("_") fails
        z.writestr("Pkg/_Leading.class", b"")         # indexOf("/_") fails
        z.writestr("Inner_Class$1.class", b"")        # "$" fails
        z.writestr("lower/Case_Thing.class", b"")     # isLowerCase(charAt(0)) + "/" skips
        z.writestr("readme.txt", b"")                 # not a class
    text = menus.auto_generate_config_file(str(path))
    lines = text.rstrip("\n").split("\n")
    assert lines == ['Plugins, "Top Level", Top_Level',
                     'Plugins>Pkg, "Sub Class", Pkg.Sub_Class']
    path.unlink()


def test_install_macros_is_transcribed_and_not_called():
    """**The 32-against-the-measurement question, asserted in all four directions.**

    ij1's scan finds 32 files in the team's `plugins/` that pass `validMacroName`, and
    `install_plugins` does not call `install_macros` on them. The four facts that decide it:

      * `command-inventory.tsv` holds **no `ij.plugin.Macro_Runner` entry anywhere**, so not
        one row on Fiji's bar was installed by `installMacro`;
      * **22** of the 32 labels *are* on Fiji's bar, every one as a `script:` row from
        Fiji's own bridge — same file, same label, different command. Those are #71's;
      * the other **8** are on Fiji's bar nowhere at all, and all eight are `.txt`;
      * so calling it would put 22 rows on with the wrong command and 8 rows Fiji does not
        have, which `command_survey --check` fails on by design.

    **Two of these numbers moved under
    [#71](https://github.com/aseeber/PyFiji/issues/71).** They read 22 and 10 here, and the
    10 was wrong: `Examples/chess_.py` and `Examples/downsample_.js` **are** on Fiji's bar,
    as `chess ` and `downsample `, because SciJava does not `.trim()` where
    `installMacro` does. Asserted both ways below — 22 under `installMacro`'s label and 24
    under SciJava's — so the trim is the difference and not a mystery.

    **And what suppresses them is now established**: `LegacyExtensions.suppressIJ1ScriptDiscovery`
    patches `Menus.validMacroName` to `return false`, so ij1's macro scan contributes nothing
    under Fiji. #69 searched for `installMacros`, `macroFiles` and `Macro_Runner` and found no
    strings, which was true and the wrong search — the patch names the *gate*, not the caller.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    assert len(menus._macro_files) == 32
    menus.reset_menu_bar()
    table = menus.get_commands()
    assert not [v for v in table.values() if "Macro_Runner(" in v], (
        "installMacros is not called: Fiji's bar has no Macro_Runner entry either")
    measured = {row["label"] for row in reference()}
    labels = [_macro_label(name) for name in _macro_files_of(FIJI_APP)]
    assert sum(1 for label in labels if label in measured) == 22
    assert sum(1 for label in labels if label not in measured) == 10
    # **The same 32 files under SciJava's rule, which does not trim**: 24 present, 8
    # absent, and every absent one a `.txt`. The pair of counts is the assertion — 22 and
    # 24 differ by exactly the two files whose label ends in a space.
    untrimmed = [_macro_label(name) + (" " if name.split("/")[-1].rsplit(".", 1)[0]
                                       .endswith("_") else "")
                 for name in _macro_files_of(FIJI_APP)]
    assert sum(1 for label in untrimmed if label in measured) == 24
    absent = [n for n, label in zip(_macro_files_of(FIJI_APP), untrimmed)
              if label not in measured]
    assert len(absent) == 8 and all(n.endswith(".txt") for n in absent), absent
    prefs.reset()


def _macro_files_of(app):
    prefs.reset()
    prefs.set_home_dir(str(app))
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    return list(menus._macro_files)


def _macro_label(name):
    """`installMacro`'s label rule, spelled here so the test can compare it to Fiji's."""
    name = name.split("/")[-1].replace("_", " ")
    name = name[:-3] if name.endswith((".js", ".py")) else name[:-4]
    return name.strip()


def test_install_macro_still_computes_the_label_71_has_to_differ_from():
    """The label rule itself, since the method is transcribed but not called.

    `_` to a space, then **three** characters off a `.js`/`.py` and **four** off anything
    else — arithmetic on the length, not a split on the dot. 22 of the 32 files are on
    Fiji's bar under exactly this label with a `script:` command, so #71 needs the rule
    written down to compare against rather than to reimplement.
    """
    prefs.reset()
    prefs.set_home_dir("F:/PyFiji/docs/wayfinder/ij-fixture")
    menus.reset_menu_bar()
    menus.menu_bar()
    before = len(menus.get_commands())
    item = menus.install_macro("Macros/Bulls_Eye.txt")
    assert item.label == "Bulls Eye"
    assert menus.get_commands()["Bulls Eye"] == (
        'ij.plugin.Macro_Runner("Macros' + ntpath.sep + 'Bulls_Eye.txt")')
    assert len(menus.get_commands()) == before + 1

    # **The three-character strip needs a name without a trailing underscore to bite.**
    # `chess_.py` becomes `chess .py`, and taking three or four characters off both leave
    # `chess` after `.trim()` — so a mutant that swapped them survived on that file alone.
    # `Delayed_Snapshot.py` tells them apart: `Delayed Snapshot` against `Delayed Snapsho`.
    assert menus.install_macro("Examples/Delayed_Snapshot.py").label == "Delayed Snapshot"
    assert menus.install_macro("Examples/chess_.py").label == "chess"

    # `:691-692` — the second file with the same label gets `" Macro"` appended, and the
    # test is here because `install_macros` is not called, so nothing else can reach it.
    # It tests `pluginsTable` and not the menu, so a label a *props* row already took
    # collides too.
    again = menus.install_macro("Macros/Bulls_Eye.txt")
    assert again.label == "Bulls Eye Macro"
    assert menus.get_commands()["Bulls Eye Macro"].startswith("ij.plugin.Macro_Runner(")
    prefs.reset()


def test_a_jar_row_refuses_by_naming_its_class_and_its_jars_file_name():
    """`NotIj1`, ADR 0018's third class, with the first rows that need it.

    The sentence names the class **and the jar's base name, never the path** — a refusal
    gets pasted into an issue and `--ijpath` can put the install under somebody's home
    directory. Both halves come out of the same live scan, so the version in the message
    cannot disagree with the install it was read from.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    from pyfiji.ij1 import executer
    from pyfiji.ij1.shortfall import NotTranscribed
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    menus.reset_menu_bar()
    menus.menu_bar()
    jar = menus.get_jar_file_for_menu_entry("TrakEM2 XML...")
    assert jar is not None and ntpath.sep in jar
    with pytest.raises(NotTranscribed) as caught:
        executer.NotIj1().run(("ini.trakem2.Open_Project", "TrakEM2_-1.3.8.jar"))
    assert str(caught.value) == (
        "PyFiji does not build ini.trakem2.Open_Project, "
        "which Fiji answers this row from TrakEM2_-1.3.8.jar")
    assert ntpath.sep not in str(caught.value), "the file name, never the path"
    prefs.reset()


def test_six_jar_rows_name_an_ij_class_and_stay_not_built():
    """The branch is on the entry's **namespace**, not on the fact that a jar produced the
    row — and six rows are why.

    Five `ij.plugin.URLOpener` out of `Samples_-2.0.3.jar` and one
    `ij.plugin.BrowserLauncher`. PyFiji **runs** four of them, so a branch on *"a jar
    installed this"* would tell a reader that four working rows are permanently out of
    scope. ADR 0018's axis is the promise, and this is the measurement that keeps it.
    """
    rows = [r for r in jar_listing() if r["kind"] == "entry"]
    ij_rows = [r for r in rows if r["class"].startswith("ij.")]
    assert len(ij_rows) == 6
    assert {r["class"].split("(")[0] for r in ij_rows} == {
        "ij.plugin.URLOpener", "ij.plugin.BrowserLauncher"}


def test_no_config_line_carries_a_bracket_accelerator():
    """The ticket asked whether `installJarPlugin` supplies accelerators. **The mechanism
    does and the install's data does not.**

    `add_plugin_item` already parses a trailing `[x]` — it is the same
    `parse_plugin_item` the props rows use — so a jar row *could* contribute to
    `Menus.getShortcuts()`. Not one of the 397 lines does. That is a measurement rather
    than a reading, and it is what lets the drop-down width work downstream treat the
    shortcut table as closed: 54 entries plus the macro table's one, and no jar.
    """
    entries = [r for r in jar_listing() if r["kind"] == "entry"]
    bracketed = [r for r in entries
                 if r["label"].endswith("]") and "[" in r["label"]]
    assert bracketed == []


def test_the_config_paths_go_five_levels_deep():
    """Nesting, measured — and it is deeper than the ticket's *"some paths are three deep"*.

    `Plugins>Multiview Reconstruction>Batch Processing>Tools>Cluster` is five components,
    and `get_menu`'s recursion creates every missing one. Worth asserting because the
    deepest path is where `getMenu`'s parent-fetch uses the **one-argument** overload — a
    parent created on the way to a child never reads the props file, so a five-deep jar path
    builds four submenus none of which can pick up a props row by accident.
    """
    entries = [r for r in jar_listing() if r["kind"] == "entry" and r["arm"] != "2"]
    depths = collections.Counter(r["menu"].count(">") for r in entries)
    assert max(depths) == 4, "four '>' is five path components"
    assert depths[4] == 2
    prefs.reset()


# ===========================================================================
# 7. The image canvas's popup, both of ij1's builders (#72)
# ===========================================================================

def popup_reference():
    """The popup's own 13 rows out of `command-inventory.tsv`, in Fiji's order.

    `reference()` above drops them, because every count in this file is over the **menu
    bar** and the popup is a surface of its own — 1066 is 1054 + 12, and #65 established
    that split. So this is the same file read for the rows that one excludes, and the
    labels keep the macro file's trailing space on `Capture Screen `.
    """
    with open(WAYFINDER / "command-inventory.tsv", encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)
                if r["menu"] == "<popup>"]


def measured_popup():
    return [r["label"] for r in popup_reference()]


def popup_macro_text(labels=None, name="Popup Menu"):
    """A macro file declaring the popup the way Fiji's own does.

    Built from the **measured** labels, so a test that asserts the built rows against the
    measurement is not comparing a list with itself: what is under test is
    `menu_declarations` reading a multi-line `newMenu(…, newArray(…))` and
    `install_popup_menu` turning it into rows — the whole path between the file and the
    screen. Fiji's call spans four lines (`StartupMacros.fiji.ijm:63-66`) and so does this.
    """
    labels = measured_popup() if labels is None else labels
    items = ",\n    ".join('"%s"' % label for label in labels)
    return ('var pmCmds = newMenu("%s",\n    newArray(%s));\n\n'
            'macro "%s" {\n    cmd = getArgument();\n    run(cmd);\n}\n'
            % (name, items, name))


def test_the_props_popup_family_is_read_by_a_method_of_its_own():
    """**#68's *"ten of the eleven are dead"* is true of `props_rows` and not of ij1.**

    `Menus.installPopupMenu` (`:1195-1207`) reads `popup01`-`popup11` through
    `Prefs.getString` and takes each value **whole** as the label — no `addPluginItem`, no
    `lastIndexOf(',')`, no grammar at all. So all eleven entries produce rows where
    `props_rows` parses one, and both answers are right about different readers. Asserted
    side by side, because the earlier one is the sentence most likely to be misread as a
    statement about ij1's popup.
    """
    assert menus.props_rows("popup") == [("-", "", False, "")]      # addSubMenu's grammar
    popup = menus.install_popup_menu()
    assert [i.label for i in popup.items] == [
        "Show Info...", "Properties...", "Rename...", "Measure", "Histogram",
        "Duplicate Image...", "Original Scale", "-", "Record...", "Find Commands...",
        "Capture Screen"]
    assert popup.item_count == 11


def test_the_props_popup_is_reached_through_imagejs_own_listener():
    """`mi.addActionListener(ij)` (`:1204`), so a props row is an ordinary `Executer`.

    The listener is the field that decides where a click goes and this is one of the two
    values it takes. The separator has none: `Menu.addSeparator()` makes a bare
    `MenuItem("-")` and ij1 attaches no listener to it.
    """
    popup = menus.install_popup_menu()
    named = [i for i in popup.items if not i.separator]
    assert {i.listener for i in named} == {menus.LISTENER_IMAGEJ} == {"ij.ImageJ"}
    assert [i.listener for i in popup.items if i.separator] == [None]


def test_one_props_popup_row_names_a_command_fiji_has_nowhere():
    """`popup06=Duplicate Image...` — a dead row inside dead data.

    ij1 renamed the command to `Duplicate...` and never edited the props file, so this
    label is in no menu Fiji draws and in no command table: `Executer` would fall to the
    ladder's last rung and ij1's own *"Unrecognized command"*. Left exactly as the file
    spells it, because correcting it would be PyFiji inventing a row Fiji has not got.
    """
    labels = {r["label"] for r in reference()}
    assert "Duplicate Image..." not in labels
    assert "Duplicate..." in labels
    assert "Duplicate Image..." in [i.label for i in menus.install_popup_menu().items]
    assert not executer.answers("Duplicate Image...")


def test_the_popup_is_not_a_leaf_of_the_menu_bar():
    """The 1054 + 12 split, asserted where it could be broken.

    `Menus.popup` hangs off no `MenuBar`, so every count in this repo — the 519 floor
    included — must be unmoved by installing one. A `PopupMenu` that ended up in
    `menu_bar().menus` would inflate all of them at once, and each would still look
    plausible.
    """
    before = [p for p, _ in menus.menu_bar().leaves()]
    popup = menus.install_popup_menu()
    assert [p for p, _ in menus.menu_bar().leaves()] == before
    assert popup not in menus.menu_bar().menus
    assert menus.find_menu("<popup>") is None


def test_the_macro_files_declaration_replaces_every_props_row():
    """`popup.removeAll()` (`MacroInstaller.java:313`) — the whole *"dead data"* finding.

    Both builders run, in `ImageJ`'s own order, and what is left is the macro file's 13
    rows with not one props row surviving. The labels are the measurement's, trailing space
    included, and the 12 named ones are the popup's half of the Destination's 1066.
    """
    from pyfiji.ij1 import macro_installer as mi
    menus.install_popup_menu()                                     # ImageJ.java:164
    assert menus.popup_menu().item_count == 11
    mi.install(popup_macro_text(), macros_menu=None)               # ImageJ.java:193
    popup = menus.popup_menu()
    assert [i.label for i in popup.items] == measured_popup()
    assert popup.item_count == 13
    assert len([i for i in popup.items if not i.separator]) == 12
    assert "Capture Screen " in [i.label for i in popup.items]


def test_a_macro_built_popup_row_carries_the_installers_own_listener():
    """`mi.addActionListener(this)` (`:317`) — the other value the field takes, and the
    **witness #65 measured**: all 13 rows on the running Fiji reported
    `ij.plugin.MacroInstaller`, which is how the props family was shown to be dead."""
    from pyfiji.ij1 import macro_installer as mi
    menus.install_popup_menu()
    mi.install(popup_macro_text(), macros_menu=None)
    named = [i for i in menus.popup_menu().items if not i.separator]
    assert {i.listener for i in named} == {mi.LISTENER} == {"ij.plugin.MacroInstaller"}


def test_the_popup_declaration_adds_no_row_to_plugins_macros():
    """`install`'s asymmetry: `Popup Menu` is **counted** and drawn nowhere.

    `count++` happens before the branch (`:103-104`) and only `AutoRun` undoes it (`:124`),
    so the declaration reaches `nMacros` while `installPopupMenu` takes it at `:126` and
    adds no `MenuItem` to the submenu. Three numbers on one file — see
    `test_the_measured_startup_macro_declarations_and_the_three_counts`.
    """
    from pyfiji.ij1 import macro_installer as mi
    menus.install_popup_menu()
    text = popup_macro_text() + '\nmacro "Fixture Row" {}\n'
    rows, count = mi.install(text, macros_menu=None)
    assert [r.label for r in rows] == []          # macros_menu None: no row on the bar
    assert count == 2, "the popup declaration is counted, like the row beside it"
    assert menus.macro_names() == ["Popup Menu", "Fixture Row"]
    assert menus.popup_menu().item_count == 13


def test_the_newMenu_scan_reads_a_declaration_split_over_four_lines():
    """`menu_declarations` — PyFiji's stand-in for `Program.getMenus()`.

    ij1 sees the call through a tokeniser *and* an interpreter; a scan has to cope with the
    newlines and the whitespace Fiji's own four-line call has. Asserted on the measured
    labels, so what is checked is the reading rather than the fixture.
    """
    from pyfiji.ij1 import macro_installer as mi
    assert mi.menu_declarations(popup_macro_text()) == {"Popup Menu": measured_popup()}


def test_a_commented_out_newMenu_declares_nothing():
    """The scan reuses `strip_comments`, which is the one lexer behaviour that changed an
    answer for `macro_names` (`:30`'s commented-out `AutoRunAndHide`). Same file, same
    hazard, same fix — a `newMenu` inside a comment must not build a popup."""
    from pyfiji.ij1 import macro_installer as mi
    assert mi.menu_declarations(
        '// var pmCmds = newMenu("Popup Menu", newArray("Nope"));\n') == {}


def test_an_array_the_scan_cannot_read_leaves_the_props_rows_standing():
    """**The divergence, and why it fails safe.**

    ij1 *evaluates* `newMenu`'s arguments, so they may be variables or expressions; a scan
    reads only literals. An element it cannot read drops the **whole** declaration, so
    `install_popup_menu` takes its `commands==null` branch (`:309-310`) and the popup is
    still ij1's props-built one — a state ij1 has. A popup silently one row short would be
    a measurement nobody could tell from a fact.
    """
    from pyfiji.ij1 import macro_installer as mi
    text = ('var cmd = "Measure";\n'
            'var pmCmds = newMenu("Popup Menu", newArray("Rename...", cmd));\n'
            'macro "Popup Menu" { run(getArgument()); }\n')
    assert mi.menu_declarations(text) == {}
    menus.install_popup_menu()
    mi.install(text, macros_menu=None)
    assert [i.label for i in menus.popup_menu().items][:3] == [
        "Show Info...", "Properties...", "Rename..."]
    assert menus.popup_menu().item_count == 11


def test_installPopupMenu_does_nothing_when_no_popup_has_been_installed():
    """`if (popup==null) return` (`:311-312`), and it is a state ij1 really has:
    `ImageJ.java:164` installs the popup where `addMenuBar` does not, so anything building
    a tree without going through `ImageJ`'s constructor has no popup at all."""
    from pyfiji.ij1 import macro_installer as mi
    menus.menu_bar()
    assert menus.popup_menu() is None
    assert mi.install_popup_menu("Popup Menu", {"Popup Menu": ["Rename..."]}) == []
    assert menus.popup_menu() is None


def test_a_newMenu_by_another_name_leaves_the_popup_alone():
    """`h.get(name)` returning null (`:309-310`). A macro file may declare a menu for a
    *toolbar* slot's drop-down — Fiji's own declares three — and those are not the
    popup's."""
    from pyfiji.ij1 import macro_installer as mi
    menus.install_popup_menu()
    text = ('var stacks = newMenu("Stacks Menu Tool", newArray("Add Slice"));\n'
            'macro "Stacks Menu Tool - C037" {}\n')
    assert list(mi.menu_declarations(text)) == ["Stacks Menu Tool"]
    mi.install(text, macros_menu=None)
    assert menus.popup_menu().item_count == 11


def test_every_popup_row_answers_by_naming_the_macro_interpreter():
    """The decision: ij1 sends **all** of them to a `MacroRunner`, so PyFiji names the gap.

    Not only the two rows with no command-table entry. `Rename...` has an entry and never
    reaches it, because the popup's listener is the installer and the installer runs the
    file's own `macro "Popup Menu"` block with the label as its argument.
    """
    from pyfiji.ij1 import macro_installer as mi
    from pyfiji.ij1.shortfall import NotTranscribed
    menus.install_popup_menu()
    mi.install(popup_macro_text(), macros_menu=None)
    named = [i for i in menus.popup_menu().items if not i.separator]
    assert len(named) == 12
    for item in named:
        with pytest.raises(NotTranscribed) as raised:
            mi.popup_action_performed(item.label)
        assert "macro interpreter" in str(raised.value), item.label
    assert executer.answers("Rename..."), "and the bar's own row still answers"


def test_the_popups_trailing_space_row_is_repaired_by_a_path_only_ij_run_takes():
    """**Why the interpreter cannot be shortcut**, in one row.

    `Capture Screen ` carries the macro file's own trailing space, so it is a different
    label from `Plugins ▸ Utilities ▸ Capture Screen` and has no command-table entry. ij1
    repairs it in `IJ.run`'s rename table (`IJ.java:361`), which the macro's `run(cmd)`
    reaches and a menu click — `Executer(cmd, imp)` — does not. A popup row dispatched
    straight to `do_command` would therefore break this one silently, which is the argument
    for naming the mechanism rather than borrowing the other path.

    `IJ.convert`'s table is a **named absence**, asserted rather than assumed, so the day it
    arrives this test says where to look.
    """
    from pyfiji.ij1 import ij
    bar = {r["label"] for r in reference()}
    assert "Capture Screen " in measured_popup()
    assert "Capture Screen" in bar and "Capture Screen " not in bar
    assert not executer.answers("Capture Screen ")
    assert not hasattr(ij, "convert"), "IJ.run's rename table is not transcribed yet"


@pytest.mark.skipif(not FIJI_APP.is_dir(), reason="needs the team's Fiji install")
def test_fijis_own_macro_file_declares_the_measured_popup():
    """The provenance half. The rows above are built from the labels the inventory
    measured; these come from the **file the install ships**. Two routes, one answer.

    Skipped without the install, like every other test here that reads one: what runs
    everywhere is the assertion above, and this is what ties it to the bytes.
    """
    from pyfiji.ij1 import macro_installer as mi
    text = (FIJI_APP / "macros" / "StartupMacros.fiji.ijm").read_text(encoding="latin-1")
    assert mi.menu_declarations(text)["Popup Menu"] == measured_popup()


# ===========================================================================
# 8. Both directions — the closing assertion (#74)
# ===========================================================================
# Everything above asks *"is what PyFiji shows Fiji's?"*. This section asks the converse,
# which is what [#74](https://github.com/aseeber/PyFiji/issues/74) exists for: a PyFiji
# missing 800 rows passed every assertion in this file until now, and that asymmetry was
# right while PyFiji was a subset. `tools/command_survey.py` holds the same claims for
# `--check`; here they are tiered, because *"every row Fiji shows"* is a claim about the
# machine and *"in Fiji's order"* is not.
#
# **One walk, not two.** `command_survey.tree_rows` is what the tool uses and what these
# tests call, on a window they build themselves. A second transcription of the ampersand
# rule and the `File ▸ Open Recent` redaction would be a second thing to keep true, and the
# redaction is the half where getting it wrong publishes a teammate's drive.

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey                                            # noqa: E402

#: The measurement's **menu-bar** rows, structure included: 1265 = 1057 leaves + 108 submenu
#: titles + 100 separators, the popup's 13 excluded. Every other constant in this file is over
#: the leaves; this is the one the converse assertion is over at tier 1, where the popup is
#: ij1's props-built fallback and not comparable.
#:
#: **1261 = 1054 + 107 + 100 until [#170](https://github.com/aseeber/PyFiji/issues/170)**, and
#: the four rows between them are one locally-installed jar the walk predates rather than
#: anything about PyFiji — see `ROWS_WITH_INSTALL` below for which and why nothing saw it.
MEASURED_BAR_ROWS = 1265

#: Rows of the measurement carrying a `MenuShortcut`. Coincidentally also 57, and **not**
#: `Menus.getShortcuts()`' 57: that table keys shifted entries at code + 200, and the two sets
#: differ on exactly one row — Fiji's table maps 76 to `Focus Search Bar`, whose own row draws
#: no accelerator at all, while the row that *would* draw 76 draws nothing either.
#:
#: **PyFiji draws these 57 and only these 57**, which took two tickets and they moved the
#: number in opposite directions. [#76](https://github.com/aseeber/PyFiji/issues/76) added the
#: one it lacked, `Plugins ▸ Shortcuts ▸ *recent commands` (`Ctrl+9`), through ij1's own
#: `Menus.installPlugin` called by a Fiji plugin — the `plugin03` line in the team's
#: `IJ_Prefs.txt` being that call's *receipt* rather than its cause; see
#: `menus.install_plugin`. [#109](https://github.com/aseeber/PyFiji/issues/109) then removed a
#: 58th PyFiji drew and Fiji does not, `Plugins ▸ Utilities ▸ Find Commands...`' `Ctrl+L`,
#: through `net.imagej.legacy.search.SearchBarHacker`; see `fiji_hooks.add_search_bar`.
MEASURED_ACCELERATORS = 57

#: What PyFiji draws at ADR 0017's tiers 1 and 3, structure included. 600 is
#: `LEAVES_WITH_TEAM_PREFS` plus 41 submenu titles and 40 separators — the bare tree reaches
#: 41 of Fiji's 108 submenus because the other 67 are an install's. **1278 as of
#: [#170](https://github.com/aseeber/PyFiji/issues/170)** — 1069 leaves plus all 108 and all
#: 101, the popup's separator among them, which is the whole of `command-inventory.tsv` and so
#: the same number as the reference. It was 1274 from #76 until #170's launch found four rows
#: the walk predates: `smFRETAnalyzer-1.0.0-SNAPSHOT.jar` entered `plugins/` on 2026-08-01 at
#: 22:01 and registers through the SciJava annotation index rather than a `plugins.config`,
#: which is the one door `install_drift` cannot see and so the drift nothing reported.
#: **The third surface's eight rows** (#104) — `ImageCanvas.addRoiPopupMenu`'s literal
#: `addPopupItem` calls, which `tree_rows` walks off a throwaway image window.
#:
#: A separate term rather than eight folded into the two numbers below, because they are
#: different claims. `LEAVES_WITH_TEAM_PREFS` and `MEASURED_BAR_ROWS` are what the **menu
#: bar** holds, which is what `menus.menu_bar().leaves()` and `command-inventory.tsv`
#: measure and what the 519 floor has always meant; this surface is in neither and has its
#: own reference file. Keeping it visible is what lets one number move without the other
#: silently following.
#:
#: Install-independent, and unlike the image popup that is not a coincidence: hard-coded ij1
#: source with no props line, no `newMenu` declaration and so no fallback to be a
#: non-subset of Fiji's tree. The same eight at every ADR 0017 tier, which is why it is one
#: constant and not two.
ROI_POPUP_LEAVES = 8

BARE_ROWS_WITH_TEAM_PREFS = 600 + ROI_POPUP_LEAVES
ROWS_WITH_INSTALL = 1278 + ROI_POPUP_LEAVES

#: How many rows a click **runs** — `command_survey.PARTITION`'s `"runs"` bucket — on the
#: vendored floor with the team's preferences, before #86. A term of its own rather than a
#: literal inside the partition assertion, because it is the number a built row moves and
#: `NotBuilt` is the number it moves *off*: the two have to be asserted together or a row
#: that was registered and left refusing keeps the sum right and both halves wrong.
RUNNING_ROWS = 51

#: Rows whose class is registered, transcribed and dispatching on the argument, and whose own
#: branch raises — the tenth bucket [#141](https://github.com/aseeber/PyFiji/issues/141) added to
#: `command_survey.PARTITION`. Seven `Image ▸ Type` labels on `ij.plugin.Converter`, four
#: `Image ▸ Stacks` ones on `ij.plugin.Animator`, and six `Edit ▸ Options` ones on
#: `ij.plugin.Options` as of [#224](https://github.com/aseeber/PyFiji/issues/224).
#:
#: **Eleven became seventeen by a class arriving rather than by an arm breaking**, which is the
#: direction this number is expected to move in and the reason it is a literal: #224 transcribed
#: `ij.plugin.Options` and built one of its seven labels, so six rows crossed from `NotBuilt`
#: into this bucket on the same commit that took the seventh onto `runs`. A ticket that later
#: builds `Input/Output...` moves one back the other way and has to come here and say so.
#:
#: A literal here for `SILENT_ROW_RATCHET`'s reason, and a derivation beside it at the assertion:
#: read off the declarations alone it would be a tautology, and the whole point is that a ticket
#: which builds one of the thirteen — or adds a fourteenth — has to come here and say so.
#:
#: **Seventeen became thirteen with [#303](https://github.com/aseeber/PyFiji/issues/303), and it
#: is the first time this number has gone *down*.** Both moves before it were a class arriving;
#: this one is `ij.plugin.Animator`'s four `Image ▸ Stacks` rows being built, which is the
#: sentence above describing what would happen if a ticket ever did it. It takes a whole module
#: out of the bucket — `animator.BUILT_LABELS` is now all of its `MENU_ROWS` — so the derivation
#: below drops a key rather than lowering one, and only `converter` and `options` are left.
#:
#: **Thirteen became six with [#365](https://github.com/aseeber/PyFiji/issues/365), which is the
#: second fall and the larger one — and it drops the other key.** `ij.plugin.Converter`'s seven
#: remaining `Image ▸ Type` labels all reached `runs`, so `converter.BUILT_LABELS` is now
#: `converter.LABELS` and only `options` is left in the derivation below. The paragraph above
#: predicted the shape of this: *"a ticket that later builds Input/Output... moves one back the
#: other way and has to come here and say so."*
#:
#: **What makes the fall of seven cost so little is that five of the seven are refusals**, and
#: they are ij1's own rather than PyFiji's. `8-bit Color`, `RGB Stack`, `HSB Stack`,
#: `HSB (32-bit)` and `Lab Stack` reach a `StackConverter` guard whose
#: `IllegalArgumentException` becomes the *Supported Conversions* dialog, and
#: `command-effects.tsv:149` and `:151-154` record exactly that on **both** of ADR 0014's
#: specimens — the same after-side ten times over, which is why all five are `invariant`. So a
#: row can leave this bucket by reproducing a refusal, and `RUNNING_ROWS` below is untouched
#: because none of the seven is a *new* registration: the asymmetry `- UNBUILT_ARMS` exists for.
#:
#: **6 -> 7 with [#482](https://github.com/aseeber/PyFiji/issues/482)**, and it is the first
#: arrival in this bucket that came from `NeedsMechanism` rather than from `NotBuilt`.
#: `File ▸ Save As ▸ AVI... ` had a sentence claiming the chooser was the whole of its gap;
#: the chooser landed, `run` ran, and `write_image` refused at the arm a showing overlay
#: takes. So the row is registered, reached, and refusing inside the method it reached —
#: which is what this bucket is for, and it got here by a mechanism being **paid** rather
#: than by a class being transcribed.
#:
#: **7 -> 9 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, the largest arrival
#: this bucket has had, and the first that came from `NeedsMechanism` by a mechanism being
#: **measured away** rather than paid. `Set Measurements...` and `Analyze Particles...` were
#: filed on `GridBagLayout's column-growth pass`; `GenericDialog.showDialog` returns at
#: `:1509-1512` before `pack()`, so the arm each of their cells records never asks for a
#: layout and neither row was ever behind that pass. What each is behind is its own class —
#: `Analyzer.doSetDialog:149-231`, which is one `_refuse` line, and
#: `ParticleAnalyzer.showDialog` below `:360` and then its analysis — which is the
#: definition of this bucket.
#:
#: `ij1/particle_analyzer.py` is the second module in the tree to declare `BUILT_LABELS = ()`
#: after `ij1/avi_writer.py`, and it is here for the same reason: `executer.is_built` answers
#: `True` for a one-label module with no such declaration, so without the empty tuple the row
#: would read as running. #141's eleven rows are what that would be.
#:
#: **9 -> 8 with [#564](https://github.com/aseeber/PyFiji/issues/564)**, and it is this
#: bucket's **first departure to `runs`**: every earlier move has been an arrival. Nine
#: tickets of arrivals and one of departure, which is the shape the bucket was named for —
#: *the arm is registered, reached, and not built* is a state a row leaves by somebody
#: writing the arm. `ij1/particle_analyzer.py` keeps its `BUILT_LABELS`, now naming the one
#: label, so the fallthrough this paragraph warns about is still closed from the other side.
#:
#: `OVERCOUNTED_ARMS_IN_THE_RUNS_SUM` below does **not** move with it, and the paragraph
#: under it is why: that constant counts arms inside a `len(<module>.MENU_ROWS)` term on the
#: plus side, and this row had no plus-side term at all until this commit gave it one. So a
#: departure from this bucket and a change to that compensation are independent for the
#: first time in the direction #502 predicted, having only ever been shown in the other.
UNBUILT_ARMS = 8

#: **The `runs` expression's compensation, which was `UNBUILT_ARMS` until
#: [#502](https://github.com/aseeber/PyFiji/issues/502) and is no longer the same number.**
#:
#: `- UNBUILT_ARMS` was never *about* the bucket. It is there because some terms on the plus
#: side of that expression are `len(<module>.MENU_ROWS)` — `options`' seven, `avi_writer`'s
#: one — and a `MENU_ROWS` term counts arms that do not run. Every arrival in the bucket up
#: to #482 happened to be inside such a term, so one constant served both readings and
#: nothing said they were two.
#:
#: #502's two arrivals are the first that are not. `Set Measurements...` sits under
#: `+ len(analyzer.BUILT_LABELS)`, which counts built labels and therefore never counted it;
#: `Analyze Particles...` has no plus-side term at all, because its class has never had a
#: row that runs. Subtracting either would take a row off `runs` that was never added to it.
#:
#: So the two readings are separate names now, and the one below is derived from the three
#: facts that decide it rather than pinned: which modules the plus side reads through
#: `MENU_ROWS`, and how many arms each of those declares unbuilt.
#: `test_the_eleven_outcomes_partition_every_row_pyfiji_shows` is the only reader.
OVERCOUNTED_ARMS_IN_THE_RUNS_SUM = 7

#: Every row `ij.plugin.SimpleCommands` backs — the whole of
#: [#147](https://github.com/aseeber/PyFiji/issues/147), and the largest number of rows any one
#: ticket has moved off `NotBuilt` at once.
#:
#: **Derived from the module's own two declarations and not typed**, so the term in the partition
#: says *"this class's rows, all of them"* rather than a literal that would go on being right for
#: the wrong reason if a row were quietly dropped from one table into neither.
#: `tests/test_simple_commands.py` is what holds the 24 against the inventory.
SIMPLE_COMMANDS_ROWS = (len(simple_commands.MENU_ROWS) + len(simple_commands.MENU_GAPS))

#: `File ▸ Close` and `File ▸ Close All`, which [#305](https://github.com/aseeber/PyFiji/issues/305)
#: took off `NotBuilt` as `commands.MENU_GAPS` entries and
#: [#501](https://github.com/aseeber/PyFiji/issues/501) moved into `commands.MENU_ROWS` by
#: building them.
#:
#: **This exists because the partition term below counts the wrong thing by one ticket.** What
#: `- len(commands.MENU_GAPS)` records is *rows this class took off `NotBuilt`*, and a row that
#: then starts running is still off it — so the term had to keep counting two labels that are no
#: longer in the table it reads. Every other class here is spelled as the sum of both of its
#: declarations for exactly this reason; `commands` could not be, because three of its labels
#: (`Undo`, `Open...`, `Image...`) came off `NotBuilt` at #33, #61 and #93, before this
#: arithmetic existed, and are counted in `RUNNING_ROWS` instead.
#:
#: Derived by subtracting those three rather than listing the two, so a fourth label landing in
#: `MENU_ROWS` moves this constant instead of quietly leaving the sum short.
COMMANDS_LANDED_501 = tuple(label for label in commands.MENU_ROWS
                            if label not in ("Undo", "Open...", "Image..."))

#: Every row `ij.plugin.GelAnalyzer` backs — [#290](https://github.com/aseeber/PyFiji/issues/290),
#: derived from the module's two declarations for `SIMPLE_COMMANDS_ROWS`' reason.
#:
#: **There is no split any more, and the reading that ended it is the one #290 wrote down.**
#: Reading `GelAnalyzer.java` from the top prices all seven behind `ij.gui.ProfilePlot`;
#: reading `command-effects.tsv` finds that `plotLanes` needs `nLanes > 0`, that only
#: `selectFirstLane` writes it, and that four rows therefore land in a guard whose whole body
#: is `IJ.showMessage`. #290 wrote that paragraph and then filed three of the four behind the
#: plotter anyway, and the two statements sat in one file for ten tickets.
#: [#509](https://github.com/aseeber/PyFiji/issues/509) built `IJ.showMessage` — its `ij==null`
#: arm is `System.out.println(msg)` (`IJ.java:816-817`) — and all four ran, which is the
#: paragraph collecting rather than the filing. `MENU_GAPS` is gone from that module, so this
#: is now one declaration and not two; `tests/test_gel_analyzer.py` holds the seven against
#: the inventory and drives all seven from the reference's own precondition.
GEL_ANALYZER_ROWS = len(gel_analyzer.MENU_ROWS)

#: Every row `ij.plugin.Clipboard` backs — [#304](https://github.com/aseeber/PyFiji/issues/304),
#: derived from the module's two declarations for `SIMPLE_COMMANDS_ROWS`' reason.
#:
#: **The split is five and one, and the one is `Edit ▸ Paste`.** Reading the class from the top
#: prices the two system-clipboard rows as the hard ones — they cross to the OS — and #211 had
#: already ruled both; what is left unbuildable is the row that never leaves the process, because
#: `ImagePlus.paste`'s clicked arm is `Roi.startPaste`, a floating selection the user drags. So
#: the gap is one call *below* the class, which is also why `docs/wayfinder/macro-fork.tsv:95`
#: records this row as `no fork site` and is wrong — see `tests/test_clipboard.py`.
CLIPBOARD_ROWS = (len(clipboard.MENU_ROWS) + len(clipboard.MENU_GAPS))

#: Every row `ij.plugin.filter.ImageMath` backs —
#: [#307](https://github.com/aseeber/PyFiji/issues/307), derived from the module's two
#: declarations for `SIMPLE_COMMANDS_ROWS`' reason.
#:
#: **Nineteen rows and the widest split any term here has made: sixteen onto `runs` and three
#: onto `NeedsMechanism`.** Two of the sixteen were already running before #307; the other
#: fourteen came off `NotBuilt` at once, and the reason so many moved together is that ij1's
#: class is thin — `run(ip)` is a nineteen-way `if` whose every arm is one or two calls into
#: `ImageProcessor`, so what the rows actually wanted was four `process(op, value)`
#: implementations rather than fourteen transcriptions.
#:
#: `tests/test_image_math.py` is what holds the nineteen against the inventory and asserts all
#: sixteen against the reference's own measured rows.
IMAGE_MATH_ROWS = (len(image_math.MENU_ROWS) + len(image_math.MENU_GAPS))

#: **The two labels the terms below have already counted**, and the reason this class needs a
#: second constant where `GEL_ANALYZER_ROWS` and `CLIPBOARD_ROWS` need one. `ij.plugin.filter
#: .ImageMath` is the first class to arrive here *twice*: #95 took `Multiply...` and
#: `Divide...` off `NotBuilt` onto `NeedsMechanism`, #145 moved that pair onto `runs`, and both
#: are inside the running literals above. So #307's terms are the class's rows **less this
#: pair** — subtracting `IMAGE_MATH_ROWS` whole would count them a second time and the total
#: would be short by exactly two.
#:
#: Named as the labels rather than written as `- 2`, so that the day one of them changes the
#: arithmetic breaks instead of quietly staying plausible.
IMAGE_MATH_BEFORE_307 = ("Multiply...", "Divide...")

#: What #307 moved off `NotBuilt`: every row of the class except the pair already counted.
IMAGE_MATH_ROWS_307 = IMAGE_MATH_ROWS - len(IMAGE_MATH_BEFORE_307)

#: And what it moved onto `runs`: every *built* label except that pair. The two numbers differ
#: by three, which is `MENU_GAPS` — the split this class makes.
IMAGE_MATH_RUNS_307 = len(image_math.BUILT_LABELS) - len(IMAGE_MATH_BEFORE_307)

#: [#154](https://github.com/aseeber/PyFiji/issues/154)'s three rows — `Make Binary`,
#: `Convert to Mask` and `Apply LUT` — and **two modules for one observable**, which is why the
#: term is a sum rather than one `len`. `thresholder` owns the two `Process ▸ Binary` labels and
#: `lut_applier` owns the `Image ▸ Lookup Tables` one, because a module declares the rows whose
#: label names *its* class; that the third then hands its work to the first is #146's finding
#: and not a registration (`CONTEXT.md`'s hundred-and-thirtieth caution).
#:
#: Derived for `SIMPLE_COMMANDS_ROWS`' reason. All three go to `runs` and none to
#: `NeedsMechanism`, so the same term appears in both assertions below — unlike
#: `SIMPLE_COMMANDS_ROWS`, whose two are 24 and 4.
THRESHOLDER_ROWS = len(thresholder.MENU_ROWS) + len(lut_applier.MENU_ROWS)

#: Every *label* `ij.plugin.OverlayCommands` backs —
#: [#288](https://github.com/aseeber/PyFiji/issues/288), derived for `SIMPLE_COMMANDS_ROWS`'
#: reason. Thirteen: five built and eight refusing.
#:
#: **The class backs fourteen rows and thirteen labels, and this is the first term here where
#: those two numbers differ for a reason other than `Duplicate...`'s.** `<roipopup> > Add to
#: Overlay` is a popup item whose *action command* is `Add Selection...`
#: (`ImageCanvas.java:774`), so the fourteenth row is answered by a label already in this
#: count. `Duplicate...` reaches the same arithmetic by the same route and the running
#: literals below already carry its second row, which is why `OVERLAY_COMMANDS_POPUP_ROWS`
#: below is a separate term rather than folded in.
OVERLAY_COMMANDS_ROWS = (len(overlay_commands.MENU_ROWS) + len(overlay_commands.MENU_GAPS))

#: The popup rows this class answers with a label `OVERLAY_COMMANDS_ROWS` has already counted.
#: One: `<roipopup> > Add to Overlay`. Written as the pair rather than as `1` so that the day
#: `ImageCanvas.ROI_POPUP_ROWS` changes, the arithmetic breaks instead of staying plausible.
OVERLAY_COMMANDS_POPUP_ROWS = (("Add to Overlay", "Add Selection..."),)

#: [#328](https://github.com/aseeber/PyFiji/issues/328)'s ten, and the widest **built** split
#: any term in this arithmetic has made: nine onto `runs` and one onto `NeedsMechanism`.
#: `GEL_ANALYZER_ROWS`' shape (`MENU_ROWS` + `MENU_GAPS`, the class leaving `NotBuilt` entire)
#: with its ratio inverted — that one was three built and four refused.
#:
#: The pair is written out rather than `10` for `OVERLAY_COMMANDS_POPUP_ROWS`' reason: the day
#: the slider lands, `Remove Outliers...` moves from the second dict to the first and this
#: total is expected **not** to move, which is a property a literal could not express.
#:
#: **It paid out at [#556](https://github.com/aseeber/PyFiji/issues/556) and not at
#: [#545](https://github.com/aseeber/PyFiji/issues/545)**, which is the prediction being
#: right about the mechanism and wrong about the ticket: the slider landed at #545 and the
#: row did not move, because the sentence naming the slider was naming the obstacle a walk
#: could find rather than the one that bound the row. Eleven tickets later the row moved
#: dicts, this total held at 10, and `len(MENU_ROWS)` alone now carries it — the second term
#: is `getattr` because `ij1/rank_filters.py` has **no** `MENU_GAPS` any more, and a term
#: written to survive a label crossing between two dicts has to survive one of them
#: emptying too. That is the half `OVERLAY_COMMANDS_POPUP_ROWS`' reason did not anticipate.
RANK_FILTERS_ROWS = (len(rank_filters.MENU_ROWS)
                     + len(getattr(rank_filters, "MENU_GAPS", {})))

#: [#327](https://github.com/aseeber/PyFiji/issues/327)'s four *labels*, over five rows.
#: `GEL_ANALYZER_ROWS`' shape again — the class leaves `NotBuilt` entire, two labels onto
#: `runs` and two onto `NeedsMechanism` — with one difference no term above it has: one of
#: the two declined labels is drawn at **two** paths, so this figure is one short of the
#: rows and `ANALYZER_POPUP_ROWS` below carries the other.
ANALYZER_ROWS = (len(analyzer.MENU_ROWS) + len(analyzer.MENU_GAPS))

#: The ROI popup row this class answers with a label `ANALYZER_ROWS` has already counted.
#: One: `<roipopup> > Measure`, which `image_canvas.ROI_POPUP_ROWS` gives no command of its
#: own so the dispatch falls back to the label. `OVERLAY_COMMANDS_POPUP_ROWS`' shape and
#: written the same way for the same reason — the day that tuple changes, the arithmetic
#: breaks instead of staying plausible.
#:
#: **It is the first popup row here to land on a *refusing* label rather than a built one.**
#: `Add to Overlay` runs, so #288's term only had to move `NotBuilt`; this one moves
#: `NotBuilt` and `NeedsMechanism` together, which is why the mechanism assertion below
#: stopped being an equality against `MECHANISM_GAPS` alone.
ANALYZER_POPUP_ROWS = (("Measure", None),)

#: [#302](https://github.com/aseeber/PyFiji/issues/302)'s one *label*, over two rows —
#: `ij.gui.RoiDefaultsDialog`, whose whole class leaves `NotBuilt` with **nothing** onto
#: `runs`. `len(profiler.MENU_GAPS)`' shape (a `MENU_GAPS`-only module, no matching addition
#: below) with `ANALYZER_ROWS`' complication: the label is drawn at two paths, so this figure
#: is one short of the rows and `ROI_DEFAULTS_POPUP_ROWS` carries the other.
ROI_DEFAULTS_ROWS = len(roi_defaults_dialog.MENU_ROWS)

#: The ROI popup row this class answers with the label `ROI_DEFAULTS_ROWS` has already
#: counted: `<roipopup> > Roi Defaults...`, which `image_canvas.ROI_POPUP_ROWS` gives no
#: command of its own, so the dispatch falls back to the label.
#:
#: **This is the second such row, and #327 predicted it in as many words.**
#: `ANALYZER_POPUP_ROWS`' own note says the addend below is *"spelled as the popup tuple
#: rather than as `1` so that a second such row breaks the arithmetic instead of being
#: absorbed"* — and it did break it, on the commit that registered this label. So the pair
#: `Measure`/`Roi Defaults...` is now the population of *refusing labels drawn twice*, which
#: is also the set `tests/test_roi_defaults.py` pins for the mechanism queue's own unit.
ROI_DEFAULTS_POPUP_ROWS = (("Roi Defaults...", None),)

#: `ij.plugin.Hotkeys`' rows, [#306](https://github.com/aseeber/PyFiji/issues/306) — and the
#: **first term here that cannot be written as two `len()`s**, because three of the seven rows
#: have no entry in either table. `*Z Project...`, `*Tile` and `*PNG...` are the team install's
#: `plugin00`-`plugin02` keys, and `hotkeys.py` claims them through `MENU_ANY_ARGUMENT` — the
#: declaration `executer.ANY_ARGUMENT` exists for, whose whole point is a row whose label *and*
#: argument belong to an install and so can be in no module's table.
#:
#: So the literal is a pin on the survey rather than a reading of the module, and the split
#: below is derived from it: `HOTKEYS_ROWS - len(hotkeys.MENU_GAPS)` is the three, which is what
#: `--pane tickets` counts for `ij.plugin.Hotkeys @ all tiers` less the four this class declines.
#: Read the seven off `.venv/Scripts/python.exe tools/command_survey.py --pane tickets`; it is
#: the one figure on this line a `len()` cannot re-derive, and `browser_launcher`'s five rows
#: are the precedent for that being how an `ANY_ARGUMENT` class has to be counted.
HOTKEYS_ROWS = 7

#: `ij.plugin.FFT`'s five rows, [#324](https://github.com/aseeber/PyFiji/issues/324) —
#: `GEL_ANALYZER_ROWS`' shape a fourth time: the class leaves `NotBuilt` entire, three labels
#: onto `runs` and two onto `NeedsMechanism`, with no popup addend because none of the five is
#: drawn twice.
#:
#: Two `len()`s rather than `5` for `RANK_FILTERS_ROWS`' reason, and here the day it moves is
#: nameable in both directions: `FFT` crosses when `ij.process.FHT` lands *and* the statistics
#: engine behind it does, ~~and `FFT Options...` crosses the day `arrange_grid` grows a
#: column~~. Either way this total is expected **not** to move, which is a property a literal
#: could not express — and both crossings have now happened, #352's and
#: [#502](https://github.com/aseeber/PyFiji/issues/502)'s, with the total unmoved at five
#: both times, which is the property being right rather than being untested.
#:
#: **`getattr` on the second table, because #502 emptied it.** `ij1/fft.py` declares no
#: `MENU_GAPS` at all now: every one of the five labels is a `MENU_ROWS` row. The sum has to
#: survive a module owning none of one kind, which is the same reason `executer` reads
#: `OPEN_SAMPLES_GAPS` when it is empty — an absent table is a count of zero and not a
#: reason to stop counting.
FFT_ROWS = (len(fft.MENU_ROWS) + len(getattr(fft, "MENU_GAPS", {})))

#: `Plugins ▸ Utilities`' eight rows, [#321](https://github.com/aseeber/PyFiji/issues/321) —
#: and the **first term in this arithmetic that is a submenu rather than a class**. Eight
#: labels over eight ij1 classes, seven onto `NeedsMechanism` and one onto `runs`, so
#: `NotBuilt` loses all eight and the matching addition below is `1`.
#:
#: Eight `len()`s rather than `8`, which is `RANK_FILTERS_ROWS`' reason with the unit changed:
#: the day a mechanism lands, one of these modules moves a label from `MENU_GAPS` to
#: `MENU_ROWS` and this total is expected **not** to move. That the eight terms are eight
#: *files* is the ticket's finding rather than an inconvenience — a submenu at one tier is
#: ADR 0014's unit and nothing says its rows share a class.
#:
#: **Four of the seven gaps name the same mechanism**, a non-image top-level window, which is
#: why a submenu of eight unrelated classes cost the mechanism vocabulary one name.
#: `tests/test_utilities_rows.py` is where that tally is asserted; here it is only the count.
#:
#: **#321's prediction paid out at [#535](https://github.com/aseeber/PyFiji/issues/535)**, and
#: it is the arrangement's **second** payout after #331's at #510 one term down. The sixth
#: term is now `frame_commands.MENU_ROWS` — `Commands...` runs — and the total does not move,
#: which is exactly what *"one of these modules moves a label from `MENU_GAPS` to `MENU_ROWS`
#: and this total is expected not to move"* said would happen. The `runs` addition below goes
#: 1 -> 2 in the same commit, so the split moves and the sum does not.
#:
#: The two payouts differ in one way worth keeping. #331's prediction named *which* modules
#: would move and was half wrong — `file_info_virtual_stack` re-filed instead of running —
#: where this one named none and so could not be. A prediction about an invariant is cheaper
#: to be right about than a prediction about a population, and only the second kind teaches
#: anything when it fails.
#: **And a third payout, [#538](https://github.com/aseeber/PyFiji/issues/538)**, one commit
#: after the second: `event_listener` moved its one label from `MENU_GAPS` to `MENU_ROWS`,
#: that `len()` went from reading the first table to reading the second, and this total did
#: not move. The `runs` addition below goes 2 -> 3 in the same commit.
#:
#: **Two payouts of the same prediction on consecutive commits is what the arrangement was
#: bought for and it had never been exercised twice running.** #535's entry above spends its
#: argument on *invariant predictions are cheaper to be right about than population ones*;
#: this one is the cheap kind paying out again with no new sentence to write, which is the
#: whole claim a term made of `len()`s makes about itself. Three of the eight read a
#: `MENU_ROWS` now and five read a `MENU_GAPS`, and nothing in this file had to be
#: re-counted for either crossing.
UTILITIES_ROWS_321 = (len(java_properties.MENU_GAPS)
                      + len(thread_lister.MENU_GAPS)
                      + len(event_listener.MENU_ROWS)
                      + len(benchmark.MENU_GAPS)
                      + len(control_panel.MENU_GAPS)
                      + len(frame_commands.MENU_ROWS)
                      + len(memory_monitor.MENU_GAPS)
                      + len(command_finder.MENU_ROWS))

#: `File ▸ Import`'s seven remaining rows, [#331](https://github.com/aseeber/PyFiji/issues/331)
#: — the **second** submenu term in this arithmetic after #321's, and the second where the
#: `len()`s come out of seven different files. Three onto `runs` and four onto
#: `NeedsMechanism`, so `NotBuilt` loses all seven and the matching addition below is
#: `IMPORT_ROWS_331_RUN`.
#:
#: Seven `len()`s rather than `7`, for `UTILITIES_ROWS_321`'s reason — **and the day it
#: predicted arrived at [#510](https://github.com/aseeber/PyFiji/issues/510)**. The prediction
#: was *"the day `ij.io.FileOpener` lands, two of these modules move a label from `MENU_GAPS`
#: to `MENU_ROWS` and this total is expected **not** to move, while the split below does"*,
#: and it was right about the arithmetic and half right about the labels: `raw` moved and
#: `file_info_virtual_stack` did not. Building the class showed that row stopping one call
#: **above** it, at `TiffDecoder.getTiffInfo`, so it re-filed rather than ran. The total is
#: unmoved either way, which is what seven `len()`s buy.
#:
#: **All four gaps named a mechanism that was already declared** — two `ij.io.FileOpener`, one
#: *a non-image top-level window* and one `IJ.getDirectory`'s unbuilt arms — so this was the
#: first submenu term here that cost the mechanism vocabulary **nothing**. #510 ended that
#: too, from the other direction: the re-filed row's new name is this submenu's own and no
#: other row's. `tests/test_import_rows.py` is where that tally is asserted from the registry.
#:
#: **And it predicted a second time, at
#: [#528](https://github.com/aseeber/PyFiji/issues/528)**: `text_file_reader` moved
#: `Text File... ` from `MENU_GAPS` to `MENU_ROWS`, the `len()` below changed which attribute
#: it reads, and the total did not move. That is the third exercise of what seven `len()`s
#: buy, and the first where the term that moved carries a **trailing space** in its label —
#: so the spelling a reader would most likely retype wrong is the one the arithmetic never
#: had to spell at all.
#:
#: **And a fourth time, at [#581](https://github.com/aseeber/PyFiji/issues/581)** —
#: `file_info_virtual_stack` moved `TIFF Virtual Stack...` from `MENU_GAPS` to `MENU_ROWS`,
#: four tickets after the prediction that named *that very module* and was half wrong about
#: it. #510 built `ij.io.FileOpener` and the row re-filed one call upwards instead of
#: running; #581 paid that call and the `ij.VirtualStack` behind it, and the total is
#: unmoved for the fourth time. The prediction was right about the module and wrong about
#: the ticket, which is the most a sentence of this kind can be.
IMPORT_ROWS_331 = (len(text_reader.MENU_ROWS)
                   + len(xy_reader.MENU_ROWS)
                   + len(list_virtual_stack.MENU_ROWS)
                   + len(text_file_reader.MENU_ROWS)
                   + len(raw.MENU_ROWS)
                   + len(file_info_virtual_stack.MENU_ROWS)
                   + len(avi_reader.MENU_GAPS))

#: The six of those seven that run — three at #331, `Raw...` at #510, `Text File... ` at
#: [#528](https://github.com/aseeber/PyFiji/issues/528) and `TIFF Virtual Stack...` at
#: [#581](https://github.com/aseeber/PyFiji/issues/581) — spelled as the same `len()`s so
#: that a label moving out of a gap changes this and not `IMPORT_ROWS_331`.
IMPORT_ROWS_331_RUN = (len(text_reader.MENU_ROWS)
                       + len(xy_reader.MENU_ROWS)
                       + len(list_virtual_stack.MENU_ROWS)
                       + len(text_file_reader.MENU_ROWS)
                       + len(raw.MENU_ROWS)
                       + len(file_info_virtual_stack.MENU_ROWS))

#: `Image ▸ Color`'s six remaining rows, [#335](https://github.com/aseeber/PyFiji/issues/335)
#: — the **third** submenu term in this arithmetic after #321's and #331's, and the third
#: where the `len()`s come out of as many files as there are rows. Three onto `runs` and three
#: onto `NeedsMechanism`, so `NotBuilt` loses all six and the matching addition below is
#: `IMAGE_COLOR_ROWS_335_RUN`.
#:
#: Six `len()`s rather than `6`, for `UTILITIES_ROWS_321`'s reason: the day Java2D's
#: rasterisation lands, `lut_viewer` moves a label from `MENU_GAPS` to `MENU_ROWS` and this
#: total is expected **not** to move, while the split below does.
#:
#: **The split is drawn by the reference and not by the classes**, which is this term's own
#: finding. Three of the six are measured reaching a type guard —
#: `command-effects.tsv:166`, `:168` and `:171` are all `THREW` on both specimens, because
#: neither of ADR 0014's specimens is multichannel, RGB, or a 2-or-3-slice stack — so those
#: three rows' recorded clicks complete here and `executer.is_built` calls them built.
#: The other three are two windows and a picture. A term keyed on the classes would have
#: priced `ij.plugin.RGBStackConverter`'s 291 lines above
#: `ij.plugin.frame.ColorPicker`'s 414 and got the answer backwards.
#:
#: **Three onto `runs` became four with [#499](https://github.com/aseeber/PyFiji/issues/499),
#: and the prediction two paragraphs up is the one that came true — for a different file.**
#: It named `lut_viewer` and Java2D's rasterisation as the move to expect; what moved is
#: `color_picker`, on `ij.plugin.frame.PlugInDialog`. The term is unchanged at six and
#: `IMAGE_COLOR_ROWS_335_RUN` gains the same `len()`, which is exactly the split this pair of
#: constants was written in two pieces to make visible. The prediction was right about the
#: shape and wrong about the row, which is the ordinary way a prediction about a queue is
#: right: it knew that *one* of the three gaps would move first and had no way to know which.
#:
#: **Four onto `runs` became five with [#535](https://github.com/aseeber/PyFiji/issues/535)**,
#: and the prediction three paragraphs up is still waiting. It named `lut_viewer` and Java2D's
#: rasterisation; what has moved is `color_picker` and now `channels`, both on
#: `ij.plugin.frame.PlugInDialog`. So the prediction has been right about the shape and wrong
#: about the row **twice**, and the second time is the sharper evidence: after #499 there were
#: two gaps left and it was a coin toss, and the coin came down on the same mechanism again.
#: What the queue knew and the prediction did not is that the two `PlugInDialog` rows were one
#: ticket's worth of work and `Show LUT` is a rasteriser — a prediction keyed on *which gap
#: looks smallest* loses to one keyed on *which gaps share a wall*.
IMAGE_COLOR_ROWS_335 = (len(channel_splitter.MENU_ROWS)
                        + len(channel_arranger.MENU_ROWS)
                        + len(rgb_stack_converter.MENU_ROWS)
                        + len(channels.MENU_ROWS)
                        + len(color_picker.MENU_ROWS)
                        + len(lut_viewer.MENU_GAPS))

#: The **five** of those six that run, spelled as the same five `len()`s so that a label
#: moving out of a gap changes this and not `IMAGE_COLOR_ROWS_335`. Three until #499, four
#: until #535.
IMAGE_COLOR_ROWS_335_RUN = (len(channel_splitter.MENU_ROWS)
                            + len(channel_arranger.MENU_ROWS)
                            + len(rgb_stack_converter.MENU_ROWS)
                            + len(channels.MENU_ROWS)
                            + len(color_picker.MENU_ROWS))

#: `Process ▸ Batch`'s four rows, [#340](https://github.com/aseeber/PyFiji/issues/340) — the
#: **fourth** submenu term in this arithmetic after #321's, #331's and #335's, and the first
#: of the four with **no matching addition below at all**: every one of the four moves from
#: `NotBuilt` onto `NeedsMechanism`, so `counted["runs"]` does not change and there is no
#: `_RUN` constant beside this one. #325's `profiler.MENU_GAPS` and #302's
#: `ROI_DEFAULTS_ROWS` are the nearest shapes and both are single classes.
#:
#: **Three `len()`s for four rows, and that is the term's own finding.** Every earlier submenu
#: constant here came out of as many files as it had rows; this one does not, because
#: `ij.plugin.BatchProcessor` answers two labels one argument apart (`IJ_Props.txt`'s `batch03`
#: and `batch04`). A class spanning two labels inside one submenu is what
#: `hyper_stack_maker.MENU_ROWS` is across two submenus, seen from the other side.
#:
#: **Two of the three files cost the mechanism vocabulary a name each**, where #331's four
#: gaps cost none: `batch_converter` declares `GenericDialog.addPanel` and `batch_processor`
#: declares `ij.gui.NonBlockingGenericDialog`. `batch_measure` names `IJ.getDirectory`'s
#: unbuilt arms, which `avi_reader` and `simple_commands` were already on.
#: `tests/test_batch_rows.py` §6 is where that tally is asserted from the registry.
#:
#: **The term is still four and it is no longer one kind**, as of
#: [#561](https://github.com/aseeber/PyFiji/issues/561): two of the four run and two still
#: refuse, so the sum is spelled across both declarations. ~~*"the first of the four with no
#: matching addition below at all"*~~ — `BATCH_ROWS_340_RUN` is that addition, and it arrives
#: two tickets' worth of mechanisms later than the submenu term it belongs to, which is the
#: shape `IMAGE_COLOR_ROWS_335_RUN` has had since #499 and the reason that constant is
#: spelled as `len()`s rather than as a number.
BATCH_ROWS_340 = (len(batch_measure.MENU_ROWS)
                  + len(batch_converter.MENU_ROWS)
                  + len(batch_processor.MENU_GAPS))

#: The **two** of those four that run, spelled as the same two `len()`s so that a label
#: moving out of a gap changes this and not `BATCH_ROWS_340`. Zero until #561.
BATCH_ROWS_340_RUN = (len(batch_measure.MENU_ROWS)
                      + len(batch_converter.MENU_ROWS))

#: `Edit ▸ Selection`'s four remaining rows,
#: [#314](https://github.com/aseeber/PyFiji/issues/314) — the **fifth** submenu term in this
#: arithmetic, and the one that puts the sequence #321 (7 of 8 refused), #331 (4 of 7),
#: #335 (3 of 6), #340 (4 of 4) back at its other end: **1 of 4**.
#:
#: Four `len()`s over four files for four rows, which is #331's and #335's shape rather than
#: #340's: no class here answers two labels, because the twenty labels
#: `ij.plugin.Selection` does answer are a class ticket of their own and are not in this
#: submenu term at all. That is what makes the four rows four strangers — the ticket's own
#: finding, and the reason nothing about one of them predicts another.
#:
#: ~~*"The one refusal is the row with the least arithmetic behind it ...
#: `ij.plugin.Straightener` is 260 lines and runs; `ij.plugin.RoiEnlarger` is 277 and is the
#: gap, because its measured click never reaches the eight lines that decide its cell —
#: `showDialog:69` asks for `GenericDialog.addToSameRow` first. One name to the mechanism
#: vocabulary."*~~ — [#525](https://github.com/aseeber/PyFiji/issues/525) built the widget
#: and this term became **4 of 4 running**, the first of the seven submenu terms to come out
#: whole. The name it cost the vocabulary left with it.
#:
#: **So the term loses its `_RUN` partner and keeps its shape**, which is the thing to get
#: right rather than tidy: `SELECTION_ROWS_314` is still four `len()`s over four files, and
#: the one that changed is `roi_enlarger`'s — `MENU_GAPS` to `MENU_ROWS`. A term rewritten as
#: a literal `4` would have stopped noticing a fifth row arriving in this submenu, which is
#: what every `len()` in this block is for.
SELECTION_ROWS_314 = (len(roi_enlarger.MENU_ROWS)
                      + len(roi_scaler.MENU_ROWS)
                      + len(specify_roi.MENU_ROWS)
                      + len(straightener.MENU_ROWS))

#: ~~The three of those four that run~~ — all four, since #525, and the constant stays
#: because `counted["runs"]` is what reads it: the four `len()`s are now the same four, so
#: a label leaving `MENU_ROWS` for a gap table moves this and `SELECTION_ROWS_314` together
#: where it used to move only one of them.
SELECTION_ROWS_314_RUN = (len(roi_enlarger.MENU_ROWS)
                          + len(roi_scaler.MENU_ROWS)
                          + len(specify_roi.MENU_ROWS)
                          + len(straightener.MENU_ROWS))

#: `Analyze`'s four remaining rows, [#301](https://github.com/aseeber/PyFiji/issues/301)
#: — the **seventh** submenu term in this arithmetic, and the second after #340's to
#: refuse **4 of 4**, so there is no `_RUN` constant beside it and `counted["runs"]`
#: does not move.
#:
#: Four `len()`s over four files for four rows, which is #331's, #335's, #314's and
#: #316's shape rather than #340's three-for-four.
#:
#: **What is new is that all four stop in one class, and it is not one of theirs.**
#: `ParticleAnalyzer` (1244 lines), `Calibrator` (486), `ScaleDialog` (209) and
#: `Distribution` (191) refuse at `addCheckboxGroup`, `addTextAreas`, `addPanel` and
#: `new HistogramWindow` — three widgets of `ij.gui.GenericDialog` and one window. No
#: earlier submenu term here has had its rows stopped by a single class of ij1 that none
#: of them is, and it is why the biggest class in the term is the one that gets furthest
#: from its cell. Two names to the mechanism vocabulary, where #340's four rows cost two
#: and #316's four cost none. `docs/wayfinder/analyze-rows.md` §0.
#:
#: **`Analyze Particles...` stopped being a `MENU_GAPS` row with
#: [#502](https://github.com/aseeber/PyFiji/issues/502)** without becoming a row that runs:
#: it is a `MENU_ROWS` label outside an empty `BUILT_LABELS`, i.e. `an unbuilt arm`. So the
#: first term counts both tables, which keeps the four-rows-four-files reading intact and
#: makes the term insensitive to the one thing #502 changed about it — the bucket. The
#: sentence above about the four refusing at `addCheckboxGroup` is #301's reading and two of
#: its four names have since been built; `Analyze Particles...`' own entry in
#: `particle_analyzer.py` is where the corrected one is.
#: **`Set Scale...` stopped being a `MENU_GAPS` row with
#: [#553](https://github.com/aseeber/PyFiji/issues/553)** and, unlike `Analyze Particles...`
#: above, it **runs** — so this term reads both of its tables for the same reason the first
#: term does, and `ANALYZE_ROWS_301_RUN` below is the matching addition the comment above
#: said this term did not have.
#:
#: **`Calibrate...` joined it at [#562](https://github.com/aseeber/PyFiji/issues/562)** and
#: broke this term's last bare `len(…MENU_GAPS)`, which is the point of the `getattr` idiom
#: the other two already used: a file that stops registering a gap should move the term's
#: *verdict* split and not its total, and only the two-table spelling does that. ~~Four rows,
#: four files, three verdicts: one `NeedsMechanism` (`Distribution...`), one unbuilt arm
#: (`Analyze Particles...`) and **two** that run.~~
#:
#: **Two verdicts as of [#598](https://github.com/aseeber/PyFiji/issues/598)**, which built
#: `Distribution...` — one unbuilt arm (`Analyze Particles...`) and **three** that run. The
#: last bare `len(…MENU_GAPS)` in this term lost its table with it, so all eight `len()`s
#: are `getattr` now and the total is unchanged at four, which is what the idiom was for.
ANALYZE_ROWS_301 = (len(getattr(particle_analyzer, "MENU_GAPS", {}))
                    + len(getattr(particle_analyzer, "MENU_ROWS", {}))
                    + len(getattr(calibrator, "MENU_GAPS", {}))
                    + len(getattr(calibrator, "MENU_ROWS", {}))
                    + len(getattr(distribution, "MENU_GAPS", {}))
                    + len(getattr(distribution, "MENU_ROWS", {}))
                    + len(getattr(scale_dialog, "MENU_GAPS", {}))
                    + len(getattr(scale_dialog, "MENU_ROWS", {})))

#: ~~The two~~ **three** of #301's four that run —
#: [#553](https://github.com/aseeber/PyFiji/issues/553),
#: [#562](https://github.com/aseeber/PyFiji/issues/562) and
#: [#564](https://github.com/aseeber/PyFiji/issues/564).
#: A `len()` over the tables rather than the literal `2`, which is `SELECTION_ROWS_314_RUN`'s
#: arrangement and its reason: the term and the subtraction above read the same dicts, so
#: a label moving between them moves both sides and neither has to be re-counted by hand.
#: **That is exactly what [#598](https://github.com/aseeber/PyFiji/issues/598) did**:
#: `Distribution...` left `MENU_GAPS` for `MENU_ROWS` in one file, `ANALYZE_ROWS_301` did
#: not move, and the split below it went 3/1 to 4/0 with nothing re-counted.
#:
#: **#564's addend is the one that shows what the arrangement buys.** `Analyze Particles...`
#: has been in `particle_analyzer.MENU_ROWS` since #502 without running, so adding the term
#: here is the *whole* of what that landing writes into this arithmetic — no new term beside
#: `convolver`'s, and `UNBUILT_ARMS` falling by one on the other side. A literal `2 -> 3`
#: would have said the same number and none of that.
#:
#: ~~three~~ **four** as of [#598](https://github.com/aseeber/PyFiji/issues/598), which is
#: all of them — and the addend it brings is `distribution.MENU_ROWS`, the table that
#: replaced the last bare `len(…MENU_GAPS)` in the term above. **So this is the first of
#: this file's submenu terms to reach its own ceiling**: `ANALYZE_ROWS_301_RUN` and
#: `ANALYZE_ROWS_301` now read the same four dicts, which is what *4 of 4* has to look
#: like when both sides are derivations. `ADJUST_ROWS_316` got there two years of tickets
#: earlier by a different route, because its term never counted a gap table at all.
ANALYZE_ROWS_301_RUN = (len(getattr(scale_dialog, "MENU_ROWS", {}))
                        + len(getattr(calibrator, "MENU_ROWS", {}))
                        + len(getattr(particle_analyzer, "MENU_ROWS", {}))
                        + len(getattr(distribution, "MENU_ROWS", {})))

#: `Image ▸ Adjust`'s four remaining rows,
#: [#316](https://github.com/aseeber/PyFiji/issues/316) — the **sixth** submenu term, and it
#: lands on #314's ratio rather than extending the sequence: **1 of 4 refused**, four
#: `len()`s over four files for four rows.
#:
#: **What is new is where the split falls.** Two of the four are `ij.plugin.frame.PlugInFrame`
#: subclasses whose constructor *is* the command, so a reading of the superclass would have
#: refused both — and the reference refuses only one. `Color Threshold...`'s measured cell is
#: an `IJ.error` and a `Macro.abort` reached **two statements above** the frame it never
#: builds (`ColorThresholder.java:96-98`), where `LineWidthAdjuster.java:35` is already
#: `WindowManager.addWindow(this)`. So this term's one gap and one of its three runs are the
#: same Java superclass, told apart by the committed cells and not by the class hierarchy.
#: `docs/wayfinder/adjust-rows.md` §1.
#:
#: No name to the mechanism vocabulary: `a non-image top-level window` is the queue's largest
#: entry and has been since #147. `tests/test_adjust_rows.py` §1 asserts the pair from the
#: registry.
#:
#: **4 of 4 as of [#406](https://github.com/aseeber/PyFiji/issues/406), and this is the first
#: submenu term in this file whose gap a subsequent ticket paid.** Every other term here is a
#: standing photograph of one ticket's ratio; this one has moved, because #406 built the
#: mechanism `Line Width... ` was filed under — `ui/plug_in_frame.PlugInFrame` — and the row
#: came back. That is what a mechanism ticket is supposed to do to a submenu ticket's ledger,
#: and #150's landing rule says so in as many words: *a mechanism ticket is not done until at
#: least one row that refused before it now runs, with its cell asserted.*
#:
#: **The reading #316 recorded above survives the move and is worth keeping for that reason.**
#: It said the two `PlugInFrame` rows were told apart *by the committed cells and not by the
#: class hierarchy* — and it is still the cells that tell them apart, just not the same way
#: round: `Color Threshold...` runs because its `IJ.error` arm returns before the frame, and
#: `Line Width... ` runs because the frame exists. One superclass, two rows, two different
#: reasons to be green, and neither of them is *the class is transcribed*.
ADJUST_ROWS_316 = (len(line_width_adjuster.MENU_ROWS)
                   + len(canvas_resizer.MENU_ROWS)
                   + len(color_thresholder.MENU_ROWS)
                   + len(coordinates.MENU_ROWS))

#: The four that run, spelled as the same four `len()`s so that a label moving into a gap
#: changes this and not `ADJUST_ROWS_316` — `SELECTION_ROWS_314_RUN`'s arrangement. It was
#: three `len()`s until #406 and the fourth is the one the arrangement was for: the twin
#: stayed correct across a move it was written before anybody expected.
ADJUST_ROWS_316_RUN = (len(line_width_adjuster.MENU_ROWS)
                       + len(canvas_resizer.MENU_ROWS)
                       + len(color_thresholder.MENU_ROWS)
                       + len(coordinates.MENU_ROWS))

#: `Image ▸ Hyperstacks`' three remaining rows,
#: [#317](https://github.com/aseeber/PyFiji/issues/317) — the **eighth** submenu term, and the
#: first of the eight built from **two** files rather than one per row: two of the three rows
#: are `ij.plugin.HyperStackConverter` at two arguments. It was also the first term in which
#: one module declared a label in `MENU_ROWS` and another in `MENU_GAPS`; both of those tables
#: are now `MENU_ROWS`, and the `getattr` defaults below are what let the term stay the same
#: arithmetic across the change rather than being re-derived.
#:
#: **3 of 3 run as of [#580](https://github.com/aseeber/PyFiji/issues/580)**, and the way the
#: split moved is worth more than the count. Both converter rows end at the same statement —
#: `new StackWindow(imp2)` over an image that already has a window,
#: `ImageWindow.java:107-131`'s replacing constructor — and for 263 tickets they sat on
#: opposite sides of this term because their cells could see different things.
#: `Hyperstack to Stack`'s cell is `-` on both specimens (`command-effects.tsv:210`), so the
#: guard at `HyperStackConverter.java:297-298` **is** the measured click and the replacement
#: was a divergence its oracle could not see; `Stack to Hyperstack...`'s cell moves exactly
#: `undo=1>0` (`:209`), and the two `Undo.reset()` calls that produce it are both inside the
#: replacement. That was `ij1/channel_splitter.py`'s rule applied to one class's two rows, and
#: what settled it is that **one statement freed both** — the row whose oracle could see the
#: gap and the row whose oracle could not. `docs/wayfinder/hyperstack-rows.md` §1.
#:
#: **No name to the mechanism vocabulary, and then one, and then none again**:
#: `ij.gui.ImageWindow.close` went from three rows to four at #317; #501 built it and left
#: this one row behind under `ij.gui.ImageWindow's replacing constructor`; #580 built that and
#: the entry retired with a single label to its name.
#:
#: **Both gaps left `MENU_GAPS` for `MENU_ROWS`**, the reducer's at
#: [#502](https://github.com/aseeber/PyFiji/issues/502) and the converter's at #580, and this
#: term reads both tables for the reason the `_RUN` line below gives, inverted: the *total*
#: must not notice a label changing bucket, and only the split below may. That is now the
#: eighth submenu term to have watched its whole gap table empty.
HYPERSTACK_ROWS_317 = (len(hyper_stack_converter.MENU_ROWS)
                       + len(getattr(hyper_stack_converter, "MENU_GAPS", {}))
                       + len(getattr(hyper_stack_reducer, "MENU_ROWS", {}))
                       + len(getattr(hyper_stack_reducer, "MENU_GAPS", {})))

#: ~~The one of those three that runs~~ — **all three** since #580, spelled as the same
#: `len()`s so that a label moving into or out of a gap changes this and not
#: `HYPERSTACK_ROWS_317` — `ADJUST_ROWS_316_RUN`'s arrangement, which has now recorded a row
#: moving *out* of a gap twice and into one never.
HYPERSTACK_ROWS_317_RUN = (len(hyper_stack_converter.MENU_ROWS)
                           + len(getattr(hyper_stack_reducer, "MENU_ROWS", {})))

#: `Analyze ▸ Tools`' three remaining rows,
#: [#329](https://github.com/aseeber/PyFiji/issues/329) — the **ninth** submenu term, and the
#: third of the nine to refuse **all** of its rows, after #340's 4-of-4 and #301's. So there is
#: no `_RUN` constant beside it and `counted["runs"]` does not move. Three `len()`s over three
#: files for three rows, which is the usual shape.
#:
#: **What is new is that all three stop at the same *statement*, not merely at the same
#: mechanism.** `Fitter.java:42`, `RoiManager.java:88` and `SyncWindows.java:92` are each a
#: constructor's `super(title)` — `ij.plugin.frame.PlugInFrame`'s, whose `run(String)` is empty
#: (`:27-28`), so the constructor is the command for all three. #316's term had two such
#: classes and refused one of them; this one has three and refuses three, and the classes are
#: 328, 2,987 and 1,208 lines. `ij.plugin.frame.RoiManager` is the **largest class backing any
#: row in the tree**, which makes this term #301's *"pricing a row by its class's size gets the
#: answer upside down"* at its limit: 4,523 lines of Java, one mechanism, already declared.
#:
#: No name to the mechanism vocabulary: `a non-image top-level window` goes 21 → 24, which is
#: the largest single move that entry has had. `docs/wayfinder/analyze-tools-rows.md` §1.
#:
#: **One of the three runs as of [#537](https://github.com/aseeber/PyFiji/issues/537)**, and
#: it is the largest of the three files — `ij.plugin.frame.RoiManager`, 2,987 lines. So the
#: paragraph above is still right about the *pricing* and was wrong about the order: the
#: biggest class in the tree is the first of its submenu's three to run, because what a row
#: costs is the statements between its door and its cell and not the file under it. The
#: term reads `MENU_ROWS` for that module and `MENU_GAPS` for the other two, which is
#: `HYPERSTACK_ROWS_317`'s arrangement — the total must not notice a label changing bucket.
#:
#: **All three run as of [#588](https://github.com/aseeber/PyFiji/issues/588)**, and the
#: `fitter` addend takes the `getattr` pair its two neighbours already had — #331's
#: arrangement paying out a third time on this one term, with `ANALYZE_TOOLS_ROWS_329`
#: unchanged in value across the edit. The term is now three `MENU_ROWS` and no `MENU_GAPS`
#: at all, which is the first of this file's submenu terms to be made entirely of running
#: rows, and the `NotBuilt` subtraction has still never had to move.
ANALYZE_TOOLS_ROWS_329 = (len(getattr(fitter, "MENU_ROWS", {}))
                          + len(getattr(fitter, "MENU_GAPS", {}))
                          + len(getattr(roi_manager, "MENU_ROWS", {}))
                          + len(getattr(roi_manager, "MENU_GAPS", {}))
                          + len(getattr(sync_windows, "MENU_ROWS", {}))
                          + len(getattr(sync_windows, "MENU_GAPS", {})))

#: The one of those three that runs, spelled as the same `len()` so that a label moving into
#: or out of a gap changes this and not `ANALYZE_TOOLS_ROWS_329` — `HYPERSTACK_ROWS_317_RUN`'s
#: arrangement, arriving on this term with #537. It is the eleventh `_RUN` constant and the
#: first on a submenu term that had none at all, which is why `counted["runs"]` moves here
#: for the first time since #329 wrote the term.
#: **[#547](https://github.com/aseeber/PyFiji/issues/547) adds the second addend**, and the
#: pair above is #331's arrangement paying out for the second time on this one term: the
#: `sync_windows` line moved from a bare `MENU_GAPS` to the `getattr` pair in the same commit
#: and `ANALYZE_TOOLS_ROWS_329` did not change value. Two of this submenu's three rows now run
#: and the `NotBuilt` subtraction has still never had to move.
#: **[#588](https://github.com/aseeber/PyFiji/issues/588) adds the third**, so this constant
#: and `ANALYZE_TOOLS_ROWS_329` are now the same number — the one case this pair was built to
#: survive and the one it says least about, because a term whose every row runs can no longer
#: tell the two apart. What keeps it useful is the direction it would move: a fourth row
#: joining this submenu refusing moves the total and not this.
ANALYZE_TOOLS_ROWS_329_RUN = (len(getattr(fitter, "MENU_ROWS", {}))
                              + len(getattr(roi_manager, "MENU_ROWS", {}))
                              + len(getattr(sync_windows, "MENU_ROWS", {})))

#: `Plugins ▸ Macros`' three remaining rows,
#: [#320](https://github.com/aseeber/PyFiji/issues/320) — the **tenth** submenu term. Three
#: `len()`s over three files for three rows, which is the usual shape; what is unusual is that
#: the three files are three *classes with nothing in common but a submenu*, where every
#: submenu term before it found at least two rows sharing a class or a statement.
#:
#: **1 of 3 runs, and the one that runs is the one whose class was already here.**
#: `ij1/macro_installer.py` has transcribed `install` since #65 for
#: `menus.install_startup_macro_set`'s sake and had no row of its own; this ticket wrote
#: `run`, `show_dialog` and `open_file` on top of it, so the row cost three methods rather
#: than a module. The other two are a refusal apiece —
#: `ij.plugin.Macro_Runner` on `ij.macro.Interpreter` and `ij.plugin.frame.Recorder` on
#: `a non-image top-level window` — and neither names anything the vocabulary lacked.
#:
#: **The three classes are 586, 354 and 1,029 lines and the smallest job is the largest
#: file's**, which is #301's *"pricing a row by its class's size gets the answer upside
#: down"* read from the opposite end to #329's: there the largest class in the tree cost one
#: mechanism name, here the largest of three costs a `super(title)` and the middling one costs
#: the whole macro language. `docs/wayfinder/macros-rows.md` §1.
#:
#: **2 of 3 run as of [#586](https://github.com/aseeber/PyFiji/issues/586)**, and the term
#: reads `MENU_ROWS` for `macro_runner` where it read `MENU_GAPS` — `HYPERSTACK_ROWS_317`'s
#: arrangement again, so the total must not notice. What is worth the sentence is *which*
#: ticket moved it: that one's landing row was `Image ▸ Color ▸ Invert LUTs`, three
#: submenus away, and this row came with it because `Macro_Runner.runMacro` is the
#: statement both of them stop at. The paragraph above priced this row at *"the whole
#: macro language"* and it was right; what it could not say is that a row pays for a
#: mechanism once and every other row behind that mechanism is then a re-read.
#:
#: **3 of 3 run as of [#597](https://github.com/aseeber/PyFiji/issues/597)**, and the term
#: reads `MENU_ROWS` for `recorder` where it read `MENU_GAPS` — the same arrangement a third
#: time, so the total again must not notice. The `getattr` defaults are what let the three
#: terms be written once and read either way, and this is the third ticket to use them.
MACROS_ROWS_320 = (len(macro_installer.MENU_ROWS)
                   + len(getattr(macro_runner, "MENU_ROWS", {}))
                   + len(getattr(macro_runner, "MENU_GAPS", {}))
                   + len(getattr(recorder, "MENU_ROWS", {}))
                   + len(getattr(recorder, "MENU_GAPS", {})))

#: The three of those three that run, spelled as the same `len()` so that a label moving into
#: or out of a gap changes this and not `MACROS_ROWS_320` — `HYPERSTACK_ROWS_317_RUN`'s
#: arrangement. It was two until #597 built the recorder.
MACROS_ROWS_320_RUN = (len(macro_installer.MENU_ROWS)
                       + len(getattr(macro_runner, "MENU_ROWS", {}))
                       + len(getattr(recorder, "MENU_ROWS", {})))


def built_window(home=None, prefs_file=None):
    """A real `MainWindow`, and `tree_rows`' answer for it.

    **A window rather than `menus.menu_bar()`**, which is #71's lesson holding for #74's
    assertion: `if False:` around `ui/main_window._build_menus`' bridge call left every test
    that called the installer directly green while 102 rows vanished from the application.
    The claim here is about what a user sees, so the subject has to be the widget tree.

    `prefs_file` is **`docs/wayfinder/ij-prefs-fixture.txt` and never the real one**. The
    fixture carries every real key and value with the fifteen `recent*` paths replaced by
    synthetic ones, so it produces the team's tree — `plugin00`-`plugin03` and fifteen
    `File ▸ Open Recent` rows — out of bytes this repo owns. Reading the teammate's own
    `IJ_Prefs.txt` would give the same counts and put fifteen absolute paths on a company
    drive one failed assertion away from a log.
    """
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow
    prefs.reset()
    if home is not None:
        prefs.set_home_dir(str(home))
    prefs.load(prefs_file)
    QApplication.instance() or QApplication([])
    return command_survey.tree_rows(MainWindow())


def partition_of(rows):
    """`Counter` of `command_survey.PARTITION` over the leaves of `rows`.

    Both tiers ask this and each asserts different numbers of it, which is why the count is
    shared and the assertions are not: tier 1's interesting figures are the ladder's 100 and
    the popup's 0, and tier 3's is that `silent` has not moved while 540 rows arrived.
    """
    leaves = [r for r in rows if r["kind"] not in command_survey.STRUCTURAL]
    counted = collections.Counter(
        command_survey.classify_row(r, executer.COMMANDS) for r in leaves)
    assert set(counted) <= set(command_survey.PARTITION), sorted(counted)
    assert sum(counted.values()) == len(leaves), "a row reached no branch"
    return counted


def test_pyfijis_rows_are_fijis_rows_in_fijis_order_separators_included(app):
    """**Tier 1, and the strong half.** No install, so PyFiji shows 600 of the 1274 rows —
    and they are 600 rows *in Fiji's order, with Fiji's separators between them*.

    A subsequence, which is a much stronger claim than the label and path checks above and
    needs no Fiji to make: zero insertions says PyFiji invents no row, and zero
    replacements-or-insertions together say no row is out of place, because `difflib` cannot
    align a reordered row without inventing one. What it cannot say is that nothing is
    *missing*, which is the next test and needs the install.

    The popup is excluded and the exclusion is asserted, not assumed: with no install ij1
    builds the props popup, whose ten labels Fiji draws nowhere, so it is the one surface
    where the floor is not a subset of Fiji's tree.
    """
    rows, popup_kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    assert popup_kind == "props", "no install supplied a `newMenu` declaration"
    assert len(rows) == BARE_ROWS_WITH_TEAM_PREFS
    assert (len([r for r in rows if r["kind"] not in command_survey.STRUCTURAL])
            == LEAVES_WITH_TEAM_PREFS + ROI_POPUP_LEAVES)

    d = command_survey.compare_trees(command_survey.reference_rows(popup=False), rows)
    assert d.invented == [], f"rows PyFiji shows that Fiji does not: {d.invented}"
    assert d.unalignable == [], f"rows the order cannot be paired: {d.unalignable}"
    # **One paired row is drawn differently, and it is a gate rather than a divergence.**
    # `SearchBarHacker` — the class that takes `Find Commands...`'s `Ctrl+L` away — ships in
    # `jars/imagej-legacy-1.2.0.jar`, so with no install PyFiji keeps ij1's accelerator,
    # which is what an ImageJ1 without the legacy bridge draws (ADR 0017 §4). Tier 3 asserts
    # the agreement; this asserts the gate, and spells the pair so that binding some *other*
    # key here still fails.
    assert d.mismatched == [
        ("Plugins > Utilities > Find Commands...", "accelerator", "", "Ctrl+L")], d.mismatched
    # The rest of Fiji's tree is exactly what an install contributes, so the count is
    # derivable from the two above and asserted as their difference rather than as a fourth
    # constant somebody has to keep true.
    #
    # **`+ ROI_POPUP_LEAVES` on the reference side** (#104): `MEASURED_BAR_ROWS` is the
    # menu bar's rows and the subject here is `reference_rows(popup=False)`, which is those
    # plus the ROI popup's eight. Both sides gained the same eight, so the difference is
    # unchanged — and writing it out is the point, because an install contributes none of
    # them and a term that quietly cancelled would hide that.
    assert len(d.missing) == (MEASURED_BAR_ROWS + ROI_POPUP_LEAVES
                              - BARE_ROWS_WITH_TEAM_PREFS)


def test_every_row_fijis_bar_has_pyfiji_builds_bar_all_of_them(app):
    """**Tier 3, and the ratchet is at zero.** The converse, on the team's install.

    #74 left seven rows here and named them; [#76](https://github.com/aseeber/PyFiji/issues/76)
    built all seven, so `d.missing` is empty and the list this test used to hold is gone
    rather than shortened. What replaced it is **the whole reference**: every one of
    `command-inventory.tsv`'s 1274 rows is on screen, in Fiji's order, with Fiji's
    separators, and nothing is invented.

    The seven were three mechanisms, none of them the extra-jar loop three tickets had
    credited — see `pyfiji.fiji_hooks` and `docs/wayfinder/seven-rows.md`. Two of the three
    can only be checked here, because both are gated on a class being *in the install*.

    `MISSING_ROW_RATCHET` in the tool is the same zero, checked in both directions there —
    one of the two has to be the literal a lowering ticket edits, and it is the tool's,
    because `--check` is what a reader runs. **At zero the two directions stop being
    different assertions**, and that is the point: from here a dropped row and an invented
    one both fail, and neither can hide inside an allowance.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the converse assertion is a claim about "
                    f"the machine, and ADR 0017 §6 keeps those at tier 3")
    rows, popup_kind = built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    assert popup_kind == "macro", "the install's StartupMacros declares the popup"
    gained = drifted_rows().gained
    assert len(rows) == ROWS_WITH_INSTALL + len(gained), (
        f"{len(gained)} row(s) arrived after the walk: {[r.label for r in gained]}")

    d = command_survey.compare_trees(command_survey.reference_rows(),
                                     rows, drifted={r.label for r in gained})
    assert d.invented == [] and d.unalignable == [] and d.mismatched == []
    assert [r["path"] for r in d.missing] == []
    assert len(d.missing) == command_survey.MISSING_ROW_RATCHET == 0

    # **And that every row still answers**, which is the half a row-for-row comparison cannot
    # see and #74's mutation pass is why it is here: stripping a jar row's label before keying
    # the command table takes `TurboReg ` from the table and leaves the row on screen, so the
    # tree above is byte-identical and one row has gone silent. 31 of the table's keys carry a
    # trailing space and the jar rows exist only at this tier, so this is the only place the
    # mutant is visible.
    counted = partition_of(rows)
    assert counted["silent"] == command_survey.SILENT_ROW_RATCHET, (
        [r["path"] for r in rows
         if command_survey.classify_row(r, executer.COMMANDS) == "silent"])
    assert counted["the popup installer's"] == 12, "the macro file's popup, graded"


# ======================================================================================
# THE OTHER SIDE OF THE QAction ([#198])
#
# `executer.answers(cmd)` is what the command layer says a click produces. Whether the row is
# *wired* is a different fact, on the far side of the widget, and until #198 nothing in this
# repo compared them: `_connect_command` asked `label in COMMANDS`, which #70's four generators
# had made the wrong question, and **126** rows were enabled, labelled and inert while
# `--pane pyfiji` reported zero silent rows and was right to.
#
# `docs/agents/measuring.md`: *trigger the widget rather than reasoning about the wire.*
# ======================================================================================

def _synthetic(**kw):
    """One `tree_rows`-shaped row, so a clause can be driven without a window."""
    base = {"path": "Image > Adjust > Planted", "label": "Planted", "kind": "item",
            "command": "Planted", "accel": "", "enabled": "yes",
            "registered": True, "connected": True}
    return {**base, **kw}


def test_no_row_whose_command_answers_is_left_unconnected(app):
    """**The wiring invariant, over a real window at the install tier.**

    The population is every leaf whose command `executer.answers`; the claim is that
    triggering it reaches one of `command_survey.TRIGGER_SINKS`. Driven against the tier where
    the defect was largest — `Image ▸ Lookup Tables`' 36 rows and `Plugins ▸ Macros`' 4
    exist only with an install, and the bare tree would have shown 101 of the 141 rather than
    all of them.

    No budget, deliberately, and it is the opposite call from `SILENT_ROW_RATCHET`'s: that one
    is a plan whose number comes down as rows are built, and this is an invariant no ticket
    could legitimately add to.
    """
    rows, _kind = built_window(home=FIJI_APP, prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    leaves = [r for r in rows if r["kind"] not in command_survey.STRUCTURAL]
    assert command_survey.inert_rows(leaves) == []

    # And the population is not empty, which is the half a green tick cannot show: an
    # `answers` that started returning False everywhere would satisfy the line above.
    answering = [r for r in leaves if r["registered"]]
    assert len(answering) > 1000, f"only {len(answering)} rows answer at all"
    assert all(r["connected"] or imagej.is_item_state_only(r["command"] or r["label"])
               for r in answering)


def test_the_wiring_ratchet_fires_on_the_predicate_this_ticket_replaced(app, monkeypatch):
    """**The check that the check fires**, with #198's own defect planted.

    `_connect_command`'s predicate is put back to `label in COMMANDS` — the question it
    asked from #70 until #198 — and the ratchet has to see it. Planted on the *predicate*
    rather than on a row, because a planted row proves only that a list comprehension filters:
    what has to be caught is the wrong question, which is what was actually there.

    At the bare tier, so this stays cheap; the count is the ladder's 85 `Help ▸ Examples`
    rows plus the prefs fixture's 15 `File ▸ Open Recent` and `Process ▸ Repeat Command`.
    """
    from pyfiji.ui import main_window

    def old_predicate(self, act, label):
        if label not in executer.COMMANDS:
            return
        act.triggered.connect(lambda _checked=False, l=label: self._run(l))

    monkeypatch.setattr(main_window.MainWindow, "_connect_command", old_predicate)
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    leaves = [r for r in rows if r["kind"] not in command_survey.STRUCTURAL]
    inert = command_survey.inert_rows(leaves)
    assert len(inert) == 101, sorted(r["path"] for r in inert)[:10]

    # Every one of them is a ladder row or the repeat row: nothing with a table entry went
    # inert, which is what says the old predicate was *narrow* rather than broken.
    for row in inert:
        assert row["command"] not in executer.COMMANDS or executer.is_repeat(row["command"]), \
            row["path"]


def test_the_inert_table_prints_the_redacted_path_and_never_the_command(capsys):
    """**The clause leaked six recent paths the first time it fired**, on the run that was
    proving it works, and this is the pin.

    A `File ▸ Open Recent` row's `command` *is* the absolute path of a file a teammate
    opened; `_tree_rows` redacts the `label` and the `path` to `<recent N>` and cannot redact
    the command, because the command is what a click sends. The first draft of `report_inert`
    printed `r["command"] or r["label"]`.

    **`tools/redaction_sweep.py` could not have caught this**: its surface is `git ls-files`,
    and a leak that exists only in a failure message is committed nowhere. So the pin is here,
    over the render rather than over the tree.
    """
    # **Not a `C:\\Users\\...` path**, deliberately: `tools/redaction_sweep.py` sweeps
    # every tracked file for exactly that shape, so a realistic-looking literal here
    # would be a hit in the file testing the redaction. A drive letter and a folder are
    # all this needs — what is being asserted is that `command` is not printed at all.
    leaked = r"D:\imaging\run 12\slide 3.tif"
    rows = [_synthetic(path="File > Open Recent > <recent 1>", label="<recent 1>",
                       command=leaked, connected=False)]
    report = command_survey.Report()
    command_survey.report_inert(report, rows)
    out = capsys.readouterr().out
    assert report.failures == 1
    assert "<recent 1>" in out
    assert leaked not in out and "imaging" not in out and "slide 3" not in out


def test_the_item_state_only_row_is_exempt_and_the_exemption_is_load_bearing(capsys):
    """`Autorun Examples` is wired to `toggled`, not `triggered`, because a
    `CheckboxMenuItem` sends an `ItemEvent` — so it is `connected is False` and is not a
    gap. One name for the exemption (`imagej.is_item_state_only`), asked here and by
    `tree_rows`' `registered`, so the two readings of that row cannot drift apart.

    **Load-bearing rather than decorative**: without it the ratchet is red on a correct tree,
    which is the false positive that gets a ratchet turned off.
    """
    row = _synthetic(path="Help > Examples > Autorun Examples", label="Autorun Examples",
                     command="Autorun Examples", connected=False)
    assert imagej.is_item_state_only("Autorun Examples")
    assert command_survey.inert_rows([row]) == []
    assert command_survey.inert_rows([_synthetic(connected=False)]) != [], (
        "and any other row in the same state is a finding, so the exemption is the name "
        "and not the state")


def test_the_trigger_oracle_covers_every_wire_ui_makes():
    """`TRIGGER_SINKS` is complete, asserted against `ui/main_window.py` itself.

    The oracle is *"triggering this row reached one of these methods"*, and it is only sound
    while they are where every `triggered.connect` in `ui/` lands. An undeclared destination
    would make a correctly-wired row read as **inert** — a false positive, which is how a
    ratchet gets turned off rather than fixed. So the count is pinned: four connect sites,
    three sinks.

    Three of the four connect **unconditionally** (the image popup's, the ROI popup's and the
    live bar's), which is why neither popup surface could ever have had this defect and why
    #198's 126 were all on the bar.

    **It was three sites and two sinks until
    [#515](https://github.com/aseeber/PyFiji/issues/515)**, which added `add_item` — the peer
    half of the menu tree, where a row that arrives *after* `_build_menus` gets its `QAction`.
    That one is unconditional for a sharper reason than the popups': ij1 attaches the listener
    at `Menus.java:1521` and writes `pluginsTable` at `:1522`, so at wire time there is
    nothing for `answers` to answer. **No row of the measured inventory reaches it** — every
    one of those is drawn by the walk — so the oracle got wider without what it reads getting
    wider, and this test is what says so.
    """
    source = (pathlib.Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ui"
              / "main_window.py").read_text(encoding="utf-8")
    sites = [ln for ln in source.splitlines() if "triggered.connect" in ln]
    assert len(sites) == 4, sites
    for sink in command_survey.TRIGGER_SINKS:
        assert f"self.{sink}(" in source, sink
    assert source.count("self._run_popup_row(") == 2, "the two popups, wired unconditionally"


def test_repeat_command_is_answered_by_the_click_constructor_and_is_not_an_exception(app):
    """The third thing [#198](https://github.com/aseeber/PyFiji/issues/198) asked, and the
    answer is **no exception**.

    `LADDER_GAPS["repeat"]` is reachable only through `set_as_repeat_command`, so connecting
    the row could have lit a sentence no gesture can produce. It does not: `Executer.start`'s
    `:37-38` swaps the label for the previous one *before* `runCommand`, so a click
    re-dispatches whatever ran last and the ladder's repeat rung is never reached from the bar.
    [#113](https://github.com/aseeber/PyFiji/issues/113) ruled this and #198 is where a user
    could first see it.

    **An empty slot does nothing at all, and that is ij1's own measured answer** —
    `Executer.run`'s `:55-56` returns before the listeners, before the recorder and before any
    lookup, which `docs/wayfinder/repeat-command-fiji.tsv`'s case `A_fresh` records. So the
    first click of a session is silent on purpose and is not a gap this ratchet should see.
    """
    executer.set_as_repeat_command(None)
    assert executer.answers("Repeat Command"), "`is_repeat` is the first rung of `answers`"

    # **`start`, not `__init__`** — the swap is the *threaded* constructor's (`:37-44`), which
    # is what a click uses and what `IJ.run` does not. The thread is joined so the answer is
    # this call's rather than the next assertion's.
    ex = executer.Executer("Repeat Command")
    ex.start().join(timeout=10)
    assert ex.command is None, "`:38` with an empty slot"
    assert ex.run() is None, "`:55-56` — and before the listeners, which is case A_fresh"

    executer.set_as_repeat_command("Invert LUT")
    again = executer.Executer("Repeat Command")
    again.start().join(timeout=10)
    assert again.command == "Invert LUT", (
        "`:38` — the click re-dispatches the previous LABEL through the ordinary table, so "
        "`LADDER_GAPS['repeat']` is never reached from the bar")
    assert again.repeating_command is True, "`:40`"
    executer.set_as_repeat_command(None)


# ======================================================================================
# THE HEADLINE'S UNIT ([#286])
#
# `--pane pyfiji` printed `runs 76` and `runs 71` twenty lines apart in one invocation. The
# partition was right: `built = [l for l, (f, _a) in commands.items() if is_built(f, l)]` is a
# count of registered **labels**, offered in a sentence whose subject is *"Fiji's 1077 leaves"*.
# #70 corrected the statement one line below it — `shown = {r["path"] for r in ours}` — and left
# this one, with the comment explaining exactly this hazard sitting between them.
#
# Nothing graded it. `report.note` prints and asserts nothing, and the pane's other assertions
# ask whether PyFiji invents a label or misplaces a row. So the figures come out of
# `command_survey.headline()` as a dict now, and `headline_findings()` grades the dict against
# derivations that did not produce it — which is the only way a clause over a *printed number*
# can be told from its own deletion.
#
# One plant per clause. `command_survey` has no `tests/test_command_survey.py` and is in
# `check_clauses.NO_TEST_FIRST`; giving it one would move that pin, put the tool in `SEAM_OWED`,
# and oblige a `findings()` over all nine panes. This module already imports the tool and pins
# its partition, so this is where the clauses are graded.
# ======================================================================================

def _headline_tags(figures, ours, commands, orphans, **kw):
    """The tags `headline_findings` raises, so a plant can assert *this clause, alone*."""
    return {f.split(":", 1)[0]
            for f in command_survey.headline_findings(figures, ours, commands, orphans, **kw)}


def _real_headline():
    """`(figures, ours, commands, orphans)` for the tree `--pane pyfiji` grades.

    **`built_window` and not `command_survey.pyfiji_rows()`**, which is the tool's own walk and
    is wrong here twice. It calls `prefs.load()`, which raises `PrefsLoadedTooLate` once anything
    in the suite has served a preference from its default; and it is memoised, so the first test
    to reach it in a session decides which tree every later one grades — a run selected with
    `-k` saw 425 registered rows and a full run saw 422.

    The fixture tier reproduces the tool's own figures exactly — 527 leaves, 425 registered rows,
    71 running, 8 registrations no row carries — out of bytes this repo owns rather than out of a
    teammate's `IJ_Prefs.txt`. See `built_window`.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    ours = [r for r in rows if r["kind"] not in command_survey.STRUCTURAL]
    ref_paths = {r["path"] for r in command_survey.reference_leaves()}
    orphans = {r["label"]
               for r in command_survey.read_tsv("command-inventory-orphans.tsv")}
    return (command_survey.headline(ours, executer.COMMANDS, ref_paths),
            ours, executer.COMMANDS, orphans)


def test_the_headline_and_the_partition_agree_on_runs_in_one_invocation(app):
    """#286's reading, as an assertion. The two numerals were 76 and 71.

    Both sides derived here rather than read off the tool's own figure: the left is what the
    headline prints and the right is `PARTITION`'s bucket counted from `classify_row`, which is
    what `report_partition` prints five lines below it.
    """
    figures, ours, commands, _orphans = _real_headline()
    counted = collections.Counter(
        command_survey.classify_row(r, executer.COMMANDS) for r in ours)
    assert figures["runs"] == counted["runs"]

    # And the two units really are different, which is the half a matching pair cannot show:
    # if every built label sat on exactly one row the fix would be invisible and the old code
    # would have been right by accident.
    built = [l for l, (f, _a) in commands.items() if command_survey.is_built(f, l)]
    assert len(built) != figures["runs"], (
        f"{len(built)} built labels and {figures['runs']} running rows — the two units have "
        f"converged, so this ticket's defect is no longer observable and the pin is stale")


def test_every_headline_clause_is_silent_on_the_real_tree(app):
    """The clean run, without which each plant below proves only that a list comprehension
    filters."""
    assert _headline_tags(*_real_headline()) == set()


def test_the_defect_this_ticket_found_fires_the_runs_clause_and_only_it(app):
    """**#286's own bug, planted**: the headline's `runs` put back to a count of built labels.

    Planted on the *figure* rather than on a row, because what has to be caught is the wrong
    unit, which is what was actually there. A planted row would show that the clause reads its
    population; it would not show that the clause reads the number the reader sees.
    """
    figures, ours, commands, orphans = _real_headline()
    built = [l for l, (f, _a) in commands.items() if command_survey.is_built(f, l)]
    assert _headline_tags({**figures, "runs": len(built)}, ours, commands, orphans) == {"runs"}


def test_a_label_count_in_the_registered_figure_fires_the_registered_clause(app):
    """The second of the two wrong numbers, planted as `len(commands)`.

    **This plant cannot use the real tree's own coincidence**, and that is the finding worth
    keeping: `len(commands)` is 425 and the rows the drawn registrations sit on are also 425 —
    425 registered labels, 417 of them drawn, on 425 rows. So the defect the pane shipped is
    *invisible* in this figure today, and the clause is written over a projection rather than
    over a count so that it separates the moment one drawn label gains a path. The plant is
    therefore an explicit wrong number, and the assertion below pins the coincidence so that a
    tree where the two diverge turns this test red rather than leaving it quietly weaker.
    """
    figures, ours, commands, orphans = _real_headline()
    assert len(commands) == figures["registered"], (
        "the two units have diverged — good news, and this test should now plant "
        "`len(commands)` directly")
    assert _headline_tags({**figures, "registered": figures["registered"] + 1},
                          ours, commands, orphans) == {"registered"}


def test_pre_table_names_every_bucket_classify_row_decides_before_the_table(app):
    """**`PRE_TABLE` is a tuple somebody typed, so it is read off the source rather than
    trusted** — `report_ruled_rows`' argument for `NO_FAITHFUL_FORM`, one function over.

    It matters because it is the *only* live part of the label-to-row join. The obvious clause —
    built labels projected onto the paths that carry them **are** the running rows — was written,
    and `build/mutate286.py` found it the one survivor of seven: `classify_row` returns `runs`
    exactly when the row's command finds a built entry and no earlier branch fired, so the two
    sets are equal by construction and no plant can separate them. A theorem is not a ratchet.

    What can go stale is this tuple. A third branch added above `entry = commands.get(command)`
    and not named here would leave `report_headline`'s residue silently wrong, so the population
    is derived from the function's own body: every string a `return` hands back before the table
    is consulted.
    """
    tree = ast.parse(textwrap.dedent(inspect.getsource(command_survey.classify_row)))
    fn = tree.body[0]
    lookup = [n.lineno for n in ast.walk(fn)
              if isinstance(n, ast.Assign)
              and any(getattr(t, "id", None) == "entry" for t in n.targets)]
    assert len(lookup) == 1, "one command-table lookup, or this reading is not sound"
    early = {n.value.value for n in ast.walk(fn)
             if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant)
             and n.lineno < lookup[0]}
    assert early == set(command_survey.PRE_TABLE), sorted(early)
    assert set(command_survey.PRE_TABLE) <= set(command_survey.PARTITION)


def test_a_popup_row_whose_label_is_built_is_not_counted_as_running(app):
    """**The rows that make `PRE_TABLE` load-bearing, and they exist only on an install.**

    `Rename...`, `Duplicate...` and, since [#295](https://github.com/aseeber/PyFiji/issues/295),
    `Original Scale` are three of Fiji's twelve `<popup>` labels, and all three are
    registered here and built — so a headline that projected built labels onto rows without
    `PRE_TABLE` would read three rows as running that a click files under the popup installer —
    `MacroInstaller.actionPerformed` never reaches an `Executer`. A checkout with no install
    draws ij1's props fallback and none of the twelve, so the residue is 0 here and 3 there.

    **Two became three by a row ticket landing**, which is the direction this list moves in:
    every one of the twelve popup labels is also a bar row somewhere, so a ticket that builds
    the bar row adds one here without touching a popup. `Image ▸ Zoom ▸ Original Scale` is
    `<popup> ▸ Original Scale`, and #295 built it. The list is derived from the reference and
    the registry, so it cannot go stale; it is *asserted* as a literal so that a ticket which
    adds a fourth has to come here and say so.

    **Three became four with [#321](https://github.com/aseeber/PyFiji/issues/321)**, and it
    came here and said so: `Plugins ▸ Utilities ▸ Find Commands...` is `<popup> ▸ Find
    Commands...` as well, and that ticket built the bar row. Four of Fiji's twelve popup
    labels are now built bar rows, and the mechanism is unchanged — a click on the popup entry
    still reaches `MacroInstaller.actionPerformed` and no `Executer`, which is why the residue
    this test plants is what `PRE_TABLE` has to exclude.

    **Four became five with [#330](https://github.com/aseeber/PyFiji/issues/330)**, and this
    one is not an install's label at all: `Edit ▸ Paste Control...` is `<popup> ▸ Paste
    Control...` because `Menus.addPopupMenu` copies the Edit block, so the fifth arrival comes
    from ij1's **own** source where the four before it came from Fiji's props popup. That does
    not move the mechanism — a click on the popup entry still reaches
    `MacroInstaller.actionPerformed` and no `Executer` — and it is worth saying, because the
    paragraph above reads the list as *twelve of Fiji's popup labels* and it is now four of
    those and one of ij1's.

    **Five became six with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and the
    sixth is the first to arrive because the *menu-bar* row behind it was built: `Record...`
    is `IJ_Props.txt:20`'s `popup09`, a bare label with no class of its own, and
    `ij1/recorder.py`'s `MENU_ROWS` entry is what makes `commands` hold it. The five before
    it were each already built when this list was written. So the residue this test plants
    now has a member whose label a ticket of this campaign put in the table, which is exactly
    the case `PRE_TABLE`'s exclusion exists for and the first time it has had one.

    Asserted over a synthetic `<popup>` row rather than over an install, which is what makes
    this an offline reading of `command-inventory.tsv` and not a claim about a machine.
    """
    _figures, ours, commands, orphans = _real_headline()
    popup_labels = [r["label"] for r in command_survey.reference_leaves()
                    if r["path"].startswith("<popup> > ")]
    built_popup = [l for l in popup_labels
                   if l in commands and command_survey.is_built(commands[l][0], l)]
    assert sorted(built_popup) == ["Duplicate...", "Find Commands...", "Original Scale",
                                   "Paste Control...", "Record...", "Rename..."], built_popup
    assert not [r for r in ours if r["path"].startswith("<popup> > ")], (
        "no install, so the twelve are absent and the residue below is the whole of it")

    planted = [*ours] + [_synthetic(path=f"<popup> > {l}", label=l, command=l)
                         for l in built_popup]
    assert all(command_survey.classify_row(r, commands) == "the popup installer's"
               for r in planted[-len(built_popup):])
    figures = command_survey.headline(planted, commands, {r["path"] for r in planted})
    assert _headline_tags(figures, planted, commands, orphans) == set(), (
        "the two popup rows are excluded by PRE_TABLE, so the projection still holds")
    assert figures["runs"] == _real_headline()[0]["runs"], "and neither is counted as running"


def test_an_unshown_registration_the_orphan_file_does_not_name_fires_orphans(app):
    """The ij1 half of the eight is **derived**, not counted: `command-inventory-orphans.tsv`
    is the measurement of every label in `Menus.getCommands()` with no `MenuItem`, and
    `Menus.java:275-277` is why there are two.

    Plants on the orphan set rather than on the registry, so `ahead` — which is the unshown
    labels *minus* the orphans — does not move with it.
    """
    figures, ours, commands, orphans = _real_headline()
    assert sorted(orphans) == ["Bridge (174K)", "Lena (68K)"]
    assert _headline_tags(figures, ours, commands, orphans | {"Sphere"}) == {"orphans"}


def test_a_ninth_registration_no_row_carries_fires_the_ahead_ratchet(app):
    """A command registered for a row nobody can click, in both directions.

    The rising direction is the one #286 asks for by name. The falling one is
    `SILENT_ROW_RATCHET`'s rule: a ticket that draws one of the six has to come to the constant
    and say so, or the ratchet quietly stops being one.
    """
    figures, ours, commands, orphans = _real_headline()
    ninth = {**commands, "Planted Sample": commands["Lena (68K)"]}
    figures = command_survey.headline(ours, ninth,
                                      {r["path"] for r in command_survey.reference_leaves()})
    assert _headline_tags(figures, ours, ninth, orphans) == {"ahead"}

    # And down, which no plant is needed for: the ratchet is an argument.
    figures, ours, commands, orphans = _real_headline()
    assert _headline_tags(figures, ours, commands, orphans,
                          unshown_ratchet=command_survey.REGISTERED_UNSHOWN + 1) == {"ahead"}


def test_the_unshown_figure_is_graded_like_the_other_three(app):
    """The fourth figure is the one that cannot be a row count, so it is the one a reader is
    likeliest to take for one. It is still asserted."""
    figures, ours, commands, orphans = _real_headline()
    assert figures["unshown"] == command_survey.REGISTERED_UNSHOWN + len(orphans) == 8
    assert _headline_tags({**figures, "unshown": 0}, ours, commands, orphans) == {"unshown"}


def test_the_open_samples_block_reads_the_same_paths_the_partition_does(app):
    """#286 moved this block from `r["label"] in built` to the path, and the counts must not
    move: all 31 rows run, none refuses, none is quiet.

    The unit was wrong here too and at a scale too small to show it — no label in this submenu
    is drawn twice — which is exactly how the headline's version survived: a wrong unit that
    happens to agree is indistinguishable from a right one until the populations differ.
    """
    _figures, ours, commands, _orphans = _real_headline()
    running = {r["path"] for r in command_survey.running_rows(ours, commands)}
    rows = [r for r in ours if r["path"].startswith("File > Open Samples > ")
            and r["label"] not in (command_survey.PLACEHOLDER, "-")]
    assert len(rows) == 31
    assert len([r for r in rows if r["path"] in running]) == 31
    assert [r for r in rows if r["registered"] and r["path"] not in running] == []


def test_registered_rows_is_the_table_and_not_executer_answers(app):
    """The word `registered` means two things in this file and they differ by 102 rows.

    `row["registered"]` is `executer.answers` — the command table *or* one of
    `Executer.runCommand`'s four `else` rungs — and it is true of every row on this bar.
    `registered_rows` is the narrower question the headline has always meant. A pin, because a
    future edit that reached for the key instead of the function would print 527 and read as a
    tidy-up.
    """
    _figures, ours, commands, _orphans = _real_headline()
    assert len([r for r in ours if r["registered"]]) == len(ours) == 527
    assert len(command_survey.registered_rows(ours, commands)) == 425


def test_the_comparison_fails_on_a_dropped_row_an_invented_one_and_a_swap(app):
    """**The check that the check fires**, on a tree with a fault planted in it.

    Three planted faults and a fourth, because a comparison whose green tick has never been
    earned is `measuring.md`'s filter-that-became-a-silence: this file has 2200 passing
    assertions and the one that matters here is the one nobody has seen go red.

    A **swap** is worth its own case. It surfaces as an insertion *and* a deletion rather
    than as a `moved` run — `difflib` prefers delete-plus-insert to a replacement — so the
    property that catches a reordered row is *"zero insertions"*, not the `moved` field.
    Asserted because `compare_trees`' docstring claims exactly that, and a claim about a
    third-party algorithm's choices is not something to reason about.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    ref = command_survey.reference_rows(popup=False)
    at = next(i for i, r in enumerate(rows) if r["path"] == "Image > Crop")
    base = command_survey.compare_trees(ref, rows)

    dropped = command_survey.compare_trees(ref, rows[:at] + rows[at + 1:])
    assert len(dropped.missing) == len(base.missing) + 1
    assert [r["path"] for r in dropped.missing if r["path"] == "Image > Crop"]

    extra = dict(rows[at], path="Image > Cropp", label="Cropp")
    invented = command_survey.compare_trees(ref, rows[:at] + [extra] + rows[at:])
    assert [r["path"] for r in invented.invented] == ["Image > Cropp"]

    swapped = list(rows)
    swapped[at], swapped[at + 1] = swapped[at + 1], swapped[at]
    assert command_survey.compare_trees(ref, swapped).invented, (
        "a reordered row has to show up as an insertion — that is what makes "
        "`in Fiji's order` assertable without an index path")

    # And the fourth: a separator PyFiji stops drawing is a missing **row**, which is the
    # half of *"with the same separators"* that no leaf count could ever see.
    sep = next(i for i, r in enumerate(rows) if r["kind"] == "separator")
    gone = command_survey.compare_trees(ref, rows[:sep] + rows[sep + 1:])
    assert gone.missing[0]["kind"] == "separator"


def test_a_relabelled_bridge_row_moves_both_sides_of_the_panes_own_comparison():
    """**TIER 1.** The closure [#237](https://github.com/aseeber/PyFiji/issues/237) found, run.

    `--pane pyfiji` asserts *"every label PyFiji shows exists in Fiji's menu bar"* against
    `command-inventory.tsv`. For 106 of the 1077 leaves PyFiji's side reaches the same bytes:
    `MainWindow` → `fiji_bridge.install` → `src/pyfiji/fiji_bridge_rows.tsv`, which
    `tools/bridge_rows.py` generates **wholly** from that inventory. So an edit to the
    inventory moves both sides together and no comparison between them can see it — which is
    what this asserts, in memory, without touching either file.

    The second half is the fix: `bridge_closure` takes the reference as an argument, so a
    `declared` set that has not moved names the row. That is the seam the pane fills with
    `install_bridge_paths`, and the reason it is a free function rather than four lines inside
    the pane.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import bridge_rows

    def leaves(inv):
        return {r["parent"] + " > " + r["label"] for r in bridge_rows.rows(inv)
                if r["kind"] == "item"}

    clean = bridge_rows.inventory()
    declared = leaves(clean)
    subject = "Edit > Options > Task Monitor Bar..."
    assert subject in declared

    # The relabel. Both columns, because the inventory carries the path and the label.
    bad_inv = [dict(r) for r in clean]
    hit = next(r for r in bad_inv if r["path"] == subject)
    hit["label"] = hit["label"].replace("Bar...", "BarZZ...")
    hit["path"] = hit["path"].replace("Bar...", "BarZZ...")
    bad = "Edit > Options > Task Monitor BarZZ..."

    drawn = leaves(bad_inv)
    reference = {r["path"] for r in bad_inv
                 if r["kind"] not in command_survey.STRUCTURAL}
    assert bad in drawn and bad in reference, (
        "the closure itself: one edit moves the subject and the reference at once, so "
        "`r['path'] not in ref_paths` cannot be true of it however wrong the row is")
    assert subject not in drawn and subject not in reference

    ours = [{"path": p} for p in drawn]
    commands = {p.rsplit(" > ", 1)[-1]: None for p in drawn}
    rows, labels = command_survey.bridge_closure(ours, commands, drawn, declared)
    assert [r["path"] for r in rows] == [bad]
    assert labels == ["Task Monitor BarZZ..."]

    # And the same call against a reference that did move sees nothing — which is what the
    # pane reported for eleven tickets, and is why the argument is where it is.
    assert command_survey.bridge_closure(ours, commands, drawn, drawn) == ([], [])

    # **A move fires the path half alone, and that is the measured reason there are two.**
    # The registry is keyed by label and carries no path, so relabelling fires both halves
    # and relocating fires neither of the pane's original assertions and only this one.
    moved_inv = [dict(r) for r in clean]
    hit = next(r for r in moved_inv if r["path"] == subject)
    hit["menu"], hit["path"] = "Plugins", "Plugins > Utilities > " + hit["label"]
    moved = leaves(moved_inv)
    rows, labels = command_survey.bridge_closure(
        [{"path": p} for p in moved],
        {p.rsplit(" > ", 1)[-1]: None for p in moved}, moved, declared)
    assert [r["path"] for r in rows] == ["Plugins > Utilities > Task Monitor Bar..."]
    assert labels == []


def test_every_row_the_bridge_installs_is_at_a_path_the_install_itself_declares():
    """**TIER 3.** The second opinion #237 wired in, taken against the real install.

    Two readers, neither of which can be moved by an edit to a committed file:
    `scijava_index.menu_paths` reads `META-INF/json/org.scijava.plugin.Plugin` out of the
    class-path jars for the 52 `command:` rows, and `bridge_rows.derive` walks
    `plugins/Scripts`, `plugins/<Dir>` and `{jars,plugins}/*.jar!/scripts/` for the 54
    `script:` rows. `bridge_rows --check --ijpath` already held both against the **table**;
    what had never been asked is whether they name the rows PyFiji **draws**, and those are
    different subjects because `install` skips a row whose parent submenu is absent.

    The planted half is the ticket's own perturbation with the disk left alone: one relabelled
    path added to the drawn set, which the install's two readers cannot name.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the scripts and the index ship inside it")
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import bridge_rows

    bridge = command_survey.bridge_leaf_paths()
    assert len(bridge) == bridge_rows.EXPECTED["leaves"]
    declared = command_survey.install_bridge_paths(str(FIJI_APP))
    assert bridge <= declared, sorted(bridge - declared)

    bad = "Edit > Options > Task Monitor BarZZ..."
    planted = bridge | {bad}
    rows, labels = command_survey.bridge_closure(
        [{"path": p} for p in planted],
        {p.rsplit(" > ", 1)[-1]: None for p in planted}, planted, declared)
    assert [r["path"] for r in rows] == [bad]
    assert labels == ["Task Monitor BarZZ..."]


def test_a_group_key_at_a_tier_this_tool_cannot_spell_fails_the_backlog_pane(monkeypatch):
    """The clause that replaced #237's tautology, planted — and the tautology, run.

    `report_backlog`'s retired assertion was `sum(len(g["rows"])) == len(rows)` over a
    `groups` built from that same `rows` list, so no input could make it fail. Both directions
    are asserted here: the retired identity holds on a row list whose tier is nonsense, and
    the clause that replaced it does not.
    """
    rows = [{"path": "Image > Crop", "label": "Crop", "submenu": "Image",
             "tier": command_survey.NO_REFERENCE_ROW, "bucket": "NotBuilt",
             "klass": "ij.plugin.Filters", "arg": "", "iface": "PlugIn",
             "moved_nothing": None}]
    monkeypatch.setattr(command_survey, "backlog_rows", lambda ours, commands: rows)

    report = command_survey.Report()
    command_survey.report_backlog(report, [], {})
    assert report.failures == 0

    rows[0]["tier"] = "zzz-a-tier-nothing-spells"
    report = command_survey.Report()
    command_survey.report_backlog(report, [], {})
    assert report.failures == 1, "the vocabulary clause, alone"

    # The retired identity, over the same doctored rows: green, because it is a property of
    # `backlog_groups`' loop rather than a reading of the reference.
    groups = command_survey.backlog_groups(rows)
    assert sum(len(g["rows"]) for g in groups.values()) == len(rows)
    assert ({r["path"] for r in rows}
            == {r["path"] for g in groups.values() for r in g["rows"]})

    # A submenu with no name is the other half of one key being unspellable.
    rows[0]["tier"], rows[0]["submenu"] = command_survey.NOT_MEASURED, ""
    report = command_survey.Report()
    command_survey.report_backlog(report, [], {})
    assert report.failures == 1


def test_without_the_bridge_ij1_keeps_the_accelerator_fiji_takes_away(app):
    """**TIER 1.** The gate on the accelerator `Find Commands...` loses, and the *table*.

    `IJ_Props.txt`'s `utilities02="Find Commands...[l]"` gives ij1 a plain `Ctrl+L` and
    `Menus.addItem` sets the `MenuShortcut` unconditionally (`:417-427`), so PyFiji binds it
    — and with no install nothing takes it away, because the class that does
    (`net.imagej.legacy.search.SearchBarHacker`) lives in the install's `jars/`. So this is
    ij1's tree being ij1's tree, and the row measured in
    [#15](https://github.com/aseeber/PyFiji/issues/15) is what tier 3 asserts.

    **Both observables, because they are separate statements in the mechanism.** The row's
    accelerator and `Menus.getShortcuts()[76]` are written by two different lines of
    `addSearchBar`, and here neither has run — so the table still names the row that ij1's
    `add_item` put there, which is the state the overwrite starts from.

    `keys[76]` is Fiji's own measured table, and the one key missing from PyFiji's here is
    **57**, `*recent commands` — install-gated in exactly the same way, on
    `plugins/Fiji_Plugins-3.1.3.jar` this time
    ([#76](https://github.com/aseeber/PyFiji/issues/76)). Two mechanisms, two gates, and at
    tier 1 both are shut: the table is 56 because there is no install, not because a row is
    unbuilt. Tier 3 asserts 57 against 57.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    ref = command_survey.reference_rows(popup=False)
    path = "Plugins > Utilities > Find Commands..."
    assert next(r["accel"] for r in rows if r["path"] == path) == "Ctrl+L"
    assert next(r["accel"] for r in ref if r["path"] == path) == ""

    assert menus.shortcuts()[76] == "Find Commands..."
    keys = {int(r["code"]): r["label"] for r in shortcut_reference()}
    assert keys[76] == "Focus Search Bar"
    assert set(keys) - set(menus.shortcuts()) == {57}, "the other gate, and only that"


def test_the_accelerator_comparison_rebuilds_fijis_own_key_code(app):
    """Both sides through `QKeySequence`, which is what makes the comparison possible.

    The measurement records AWT's key code and a shift flag; its `accel_text` column is
    *Java's* rendering, and Java writes `Ctrl+Close Bracket` where Qt writes `Ctrl+]`. So a
    string comparison against that column would need a spelling table, and the one row it
    would be wrong about is the one nobody thought of. `accel_text()` rebuilds the sequence
    from the code instead, leaving one renderer on both sides.

    Asserted over all 57 measured accelerators, and named on the two that make the point:
    the bracket, and a shifted key where the flag is a column of its own rather than ij1's
    `+200` offset.
    """
    ref = [r for r in command_survey.reference_rows() if r["accel"]]
    assert len(ref) == MEASURED_ACCELERATORS
    by_path = {r["path"]: r for r in ref}
    assert by_path["Window > Show All"]["accel_text"] == "Ctrl+Close Bracket"
    assert command_survey.accel_text(by_path["Window > Show All"]) == "Ctrl+]"
    assert by_path["File > New > Text Window"]["accel_shift"] == "yes"
    assert command_survey.accel_text(by_path["File > New > Text Window"]) == "Ctrl+Shift+N"
    # Every one of the 57 renders to something, and to Qt's spelling of the same modifiers.
    for row in ref:
        got = command_survey.accel_text(row)
        assert got.startswith("Ctrl+"), (row["path"], got)
        assert got.count("Shift+") == (1 if row["accel_shift"] == "yes" else 0), row["path"]


def test_the_eleven_outcomes_partition_every_row_pyfiji_shows(app):
    """ADR 0018 §5's ratchet, tree-wide — `File ▸ Open Samples`' partition generalised.

    The ADR asked for three outcomes: built, refused through one of the three classes, or
    silent. The tree has **ten**, and the extras are four later tickets rather than
    scope creep — #70's ladder answers 100 rows with no command-table entry at all and would
    otherwise read as silent, #70's `Autorun Examples` is answered by
    `ImageJ.itemStateChanged` and is neither a command nor a refusal, #72's popup rows
    answer through `MacroInstaller` whatever the table says, and #141's `an unbuilt arm` is
    a row whose class is here and whose *argument's* branch is not — the one outcome no
    refusal class can name, because the class name is the name of something PyFiji has.

    Tier 1, so the numbers are the vendored floor's. What makes the sum an assertion rather
    than a tautology is that `classify_row` returns exactly one bucket per row and `silent`
    is the fallthrough: the total being right says every row reached a branch.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    counted = partition_of(rows)
    assert sum(counted.values()) == LEAVES_WITH_TEAM_PREFS + ROI_POPUP_LEAVES
    assert counted["silent"] == command_survey.SILENT_ROW_RATCHET
    assert counted["item-state-only"] == 1, "`Autorun Examples`, and it is the only one"
    assert counted["the ladder"] == 100, "15 recent paths and 85 examples; no LUTs, no macros"
    assert counted["the popup installer's"] == 0, "the props popup is not the installer's"
    # **And the refusal *split*, not only the total** — #76's mutation pass found that
    # `if not entry.startswith("ij.")` could be replaced by `if True:` and nothing went red.
    # The sum cannot see it, because turning every `NotBuilt` row into a `NotIj1` one keeps
    # each row in exactly one bucket; ADR 0018's whole point is that those two make different
    # *promises*, so the boundary between them has to be an assertion of its own. At this tier
    # nothing an install supplies is here, so every non-`ij.` entry is the bridge's or Fiji's.
    # **`+ ROI_POPUP_LEAVES`, and they land in one bucket** (#104): all eight ROI-popup
    # commands are registered and all eight are registered as refusals, so the third surface
    # moves this number and no other. It counts them a second time on purpose — the
    # partition is over *rows PyFiji shows* and `Measure` is now two rows, at
    # `Analyze > Measure` and at `<roipopup> > Measure`.
    # **And `- 1` for `Process ▸ Image Calculator...`** (#86), which is the first term to
    # come *off* this number: the row is built, so it leaves `NotBuilt` for `built` and the
    # sum above is unmoved. Spelled as a subtraction rather than folded into the 365,
    # because 365 is what the bar refused before any of this and a row built tomorrow
    # should read as another `- 1` and not as a new literal nobody can date.
    # **`- 2` as of #89**, whose `File ▸ Save As ▸ Tiff...` came off this number in the
    # *other* direction: `ij.plugin.filter.Writer` is transcribed, so the row moved from
    # `NotBuilt` to `NeedsMechanism` rather than to `runs`. Two subtractions, two
    # destinations, and the three assertions below are what tell them apart — the sum
    # cannot, because every one of these buckets is on the same side of it.
    # **`- 3` as of #87**, `Process ▸ Filters ▸ Gaussian Blur...`, which moved the same way
    # `Tiff...` did: `ij.plugin.filter.GaussianBlur` is transcribed and the row waits on
    # the runner.
    # **`- 8` as of #88**, and the five it adds all went to `runs` rather than to the
    # mechanism bucket: `Filters3D` is a plain `PlugIn`, so `Mean 3D...` and its four
    # siblings need no `PlugInFilterRunner` and a click reaches the pixels. One ticket,
    # five rows, one class — which is why this term is `- 5` in one go where the three
    # before it were `- 1` each.
    # **`- 9` as of #90**, `Image ▸ Color ▸ Merge Channels...`, which went to `runs` the way
    # #88's five did and for the same reason: `RGBStackMerge` is a plain `PlugIn`. It is the
    # first row of `Image ▸ Color`, so the subtraction is one row and a whole submenu's
    # first.
    # **`- 10` as of #91**, `Image ▸ Stacks ▸ Tools  ▸ Concatenate...`, which went to `runs`
    # for the third time running and for the third time because the ij1 class is a plain
    # `PlugIn`. It is the first row of `Tools ` a click can run, so like #90's it is one row
    # and a whole submenu's first — and it is the first of these ten that raises **nothing**
    # by name on any click.
    # **`- 12` as of #94**, `Image ▸ Duplicate...`, which went to `runs` for the fourth time
    # running because `Duplicator` is a plain `PlugIn` too — and it is the first of the twelve
    # to move **two leaves for one registration**. The row is on the menu bar *and* it is
    # `ROI_POPUP_ROWS`' fifth entry, so the term is `- 7` where #90's and #91's were `- 1`
    # each. `image_canvas.ROI_POPUP_ROWS`' docstring already said the popup's eight rows are
    # eight leaves and zero commands; this is the first ticket to demonstrate it by moving one,
    # and the arithmetic is where the demonstration shows.
    # **`- 13` as of #93**, `File ▸ New ▸ Image...`, which went to `runs` for the fifth time
    # running — and this one because `Commands` is a plain `PlugIn` **already registered under
    # two other labels**, so the term is a row and not a class. It is the first of the
    # thirteen whose ij1 class no row's `klass` column names: what #93 built is
    # `ij.gui.NewImage`, which the row reaches through `Commands`' `new` argument, so the
    # subtraction is one leaf and the build behind it is a whole class the inventory cannot see.
    # **`- 15` as of #95**, `Process ▸ Math ▸ Multiply...` and `Divide...`, which moved the way
    # `Tiff...` and `Gaussian Blur...` did — to `NeedsMechanism`, because `ImageMath` is an
    # `ExtendedPlugInFilter` and a click needs the runner. Two rows for one term, and the first
    # time this number moves by two on a class that backs **nineteen** rows: the other
    # seventeen stay in `NotBuilt`, because what is missing for them is inside
    # `ij1/image_math.py` and not underneath it. `executer.MECHANISM_GAPS`' docstring is where
    # that narrowing — the unit is the arm, not the class — is written down.
    # **`- 16` as of #106**, `Process ▸ Find Maxima...`, which went to `runs` — and it is
    # **the first row here that is not a `PlugIn` at all**. Every one of the fifteen before it
    # reached its class through `plugin.run(arg)`; this one takes `IJ.runPlugIn`'s other arm
    # (`IJ.java:215-218`) and goes through `PlugInFilterRunner`, which `executer.is_filter`
    # picks by asking for `setup`. So the term is `- 1` and the mechanism behind it is the one
    # ADR 0014 measured at 105 rows.
    #
    # **The mechanism bucket did not shrink by the same one, and that was the finding.** Four
    # rows still refused, and none of them said `PlugInFilterRunner` any more: `Tiff...` on
    # `ij.io.SaveDialog` and the three `ExtendedPlugInFilter` rows on
    # `GUI.newNonBlockingDialog`. Paying a mechanism off does not empty the queue behind it —
    # the queue re-forms behind the next one, one class deeper, and the count of waiting rows
    # went 5 → 4 rather than 5 → 0.
    #
    # **`- 19` as of #145, and the three it moves go to `runs` — off the mechanism bucket and
    # not off `NotBuilt`.** So this term is `- 0` here and `+ 3` below, which is the *first*
    # time a ticket has moved rows from `NeedsMechanism` to `runs`: every earlier subtraction
    # took rows out of `NotBuilt`, in one direction or the other. `Gaussian Blur...`,
    # `Multiply...` and `Divide...` are the three rows whose gap named
    # `GUI.newNonBlockingDialog`, and the reading that put them there stopped at the factory's
    # `if` without reading its `else` — `GUI.java:291-292` returns the plain `GenericDialog`
    # PyFiji has, and `Prefs.nonBlockingFilterDialogs` is clear on this install and by ij1's
    # own default. So the mechanism bucket went 4 → 1 without a mechanism being built, which
    # is the opposite shape from #106's and the reason both are recorded here rather than
    # folded into one number.
    # **`- SIMPLE_COMMANDS_ROWS` as of #147, and it is the largest single subtraction here
    # while adding the fewest running rows.** All 24 of `ij.plugin.SimpleCommands`' rows left
    # `NotBuilt` — four onto `runs` and **twenty** onto `NeedsMechanism` — because the class is
    # transcribed and *"ij1 answers this row with ij.plugin.SimpleCommands"* stopped being true
    # of every one of them on the same commit. So this term and the `runs` term below move by
    # 24 and 4, and the difference between them is the whole shape of a class whose arms leave
    # the class: eight distinct mechanisms behind twenty rows. See
    # `docs/wayfinder/simple-commands.md` and the ninety-fourth caution.
    # **`- THRESHOLDER_ROWS` as of #154**, and it is the first subtraction here where the three
    # rows are *one observable*: two menus, two modules, and six recorded cells of which five
    # are byte-identical. See that constant.
    # **`- len(NO_FAITHFUL_FORM)` as of [#151](https://github.com/aseeber/PyFiji/issues/151),
    # and it is the only term here that subtracts without anything being built or re-read.**
    # `Help ▸ Update ImageJ...` moves to the eleventh bucket because a *ruling* was written,
    # not because PyFiji gained a line: `ij.plugin.ImageJ_Updater` overwrites the running
    # `ij.jar` and PyFiji has none, so `NotBuilt`'s promise of a ticket was false. Read off
    # `len()` and not typed, because the table is the population and this is the count of it.
    # **`- len(browser_launcher.MENU_ROWS)` as of [#158](https://github.com/aseeber/PyFiji/issues/158)**,
    # and it is the first term here whose four rows are one *method*: all four `Help` rows are
    # `BrowserLauncher.openURL`, so the module is 200 lines for four rows and the door underneath
    # it serves eleven more. Unlike `SIMPLE_COMMANDS_ROWS` this subtraction adds four running
    # rows and leaves nothing on `NeedsMechanism` — the class's fifth row is a jar's and needs a
    # registry rule rather than a mechanism.
    # **`- len(options.MENU_ROWS)` as of [#224](https://github.com/aseeber/PyFiji/issues/224)**,
    # and it is the first subtraction here that is mostly a *move into the tenth bucket*: seven
    # rows leave `NotBuilt`, one onto `runs` and six onto `UNBUILT_ARM`. `SIMPLE_COMMANDS_ROWS`
    # split 4/20 the same way but into `NeedsMechanism`, which is a different promise — that
    # bucket says *wait for a mechanism* and this one says *wait for a ticket on this class*.
    # The class was transcribed for one row's sake: `Edit ▸ Options ▸ Conversions...` is the
    # only thing in ij1's user interface that can set `Prefs.calibrateConversions`, and a
    # branch of `Image ▸ Type ▸ 8-bit` was unreachable without it.
    # **`- len(zoom.MENU_ROWS)` as of [#295](https://github.com/aseeber/PyFiji/issues/295)**,
    # and it is the first subtraction here where every row of the class moves and all of them
    # move onto `runs`: eight labels, eight arguments, eight branches and no `UNBUILT_ARM`.
    # `SIMPLE_COMMANDS_ROWS` and `options.MENU_ROWS` both split, into `NeedsMechanism` and into
    # the tenth bucket; this one does not, because `Zoom` delegates every row to `ImageCanvas`
    # or `ImageWindow` and the arms that would have refused are methods on those two.
    # **`- GEL_ANALYZER_ROWS` as of [#290](https://github.com/aseeber/PyFiji/issues/290)**, and
    # it is the widest split any term here has made: three of the seven onto `runs` and four
    # onto `NeedsMechanism`, which is `SIMPLE_COMMANDS_ROWS`' shape rather than
    # `options.MENU_ROWS`' — nothing joins the tenth bucket, because every argument this class
    # answers has a branch and the four that refuse do it at the *row*. Written as one term
    # over both halves for the reason `SIMPLE_COMMANDS_ROWS` is: the class leaves `NotBuilt`
    # entire, and where each row went is asserted by the two additions below rather than here.
    # **`- len(new_plugin.MENU_GAPS)` as of [#294](https://github.com/aseeber/PyFiji/issues/294)**,
    # and it is `zoom.MENU_ROWS` inverted: every row of the class moves and **none** of them
    # moves onto `runs`. Nine rows, one mechanism, no split at all — which is why the term is
    # `MENU_GAPS` where every other subtraction here is `MENU_ROWS`, and why this is the first
    # module in the package that declares the one and not the other. `SimpleCommands` is the
    # nearest precedent and it still split 4/20; this class ends every arm in a text window and
    # PyFiji has no text window, so there was no fourth row to find.
    assert counted["NotBuilt"] == (365 + ROI_POPUP_LEAVES - 10 - len(filters3d.MENU_ROWS)
                                  - SIMPLE_COMMANDS_ROWS - THRESHOLDER_ROWS
                                  - len(browser_launcher.MENU_ROWS)
                                  - len(options.MENU_ROWS)
                                  - len(zoom.MENU_ROWS)
                                  - GEL_ANALYZER_ROWS
                                  - CLIPBOARD_ROWS
                                  # **`- len(new_plugin.MENU_ROWS)` joins it as of
                                  # [#495](https://github.com/aseeber/PyFiji/issues/495)**,
                                  # and the pair is the first time a term of this expression
                                  # has *split*. `ij.plugin.NewPlugin` declared `MENU_GAPS`
                                  # and nothing else for its whole history; six of its nine
                                  # rows run now and three still refuse, so the class
                                  # subtracts the same nine rows through two names instead of
                                  # one. Which name a row is under says whether it works; the
                                  # sum does not care, and that is the property this
                                  # expression is pinned for.
                                  - len(new_plugin.MENU_GAPS)
                                  - len(new_plugin.MENU_ROWS)
                                  # **`- IMAGE_MATH_ROWS_307` as of
                                  # [#307](https://github.com/aseeber/PyFiji/issues/307)**,
                                  # and at seventeen it is the largest single term ever
                                  # subtracted here — one more than `SIMPLE_COMMANDS_ROWS`'
                                  # sixteen net. Same shape as `GEL_ANALYZER_ROWS`: the class
                                  # leaves `NotBuilt` entire and the split is asserted below.
                                  # It is `_307` and not the plain `len` because this class
                                  # has been through here before; see that constant.
                                  - IMAGE_MATH_ROWS_307
                                  # **`- OVERLAY_COMMANDS_ROWS - len(OVERLAY_COMMANDS_POPUP
                                  # _ROWS)` as of
                                  # [#288](https://github.com/aseeber/PyFiji/issues/288)**,
                                  # and it is the first term here that needs a second
                                  # summand for a *row that has no label of its own*. The
                                  # class leaves `NotBuilt` entire, thirteen labels over
                                  # fourteen rows: `<roipopup> > Add to Overlay` sends
                                  # `Add Selection...`, so it moves with a label already
                                  # counted. `Duplicate...` has the same shape and predates
                                  # this arithmetic, which is why its second row sits inside
                                  # `RUNNING_ROWS` instead of beside a term.
                                  - OVERLAY_COMMANDS_ROWS
                                  - len(OVERLAY_COMMANDS_POPUP_ROWS)
                                  # **`- len(commands.MENU_GAPS)` as of
                                  # [#305](https://github.com/aseeber/PyFiji/issues/305)**, and
                                  # it is the second `MENU_GAPS` term here after #294's — but
                                  # from a module that *already had* a `MENU_ROWS`, which #294's
                                  # did not. So this is the first class to appear on both sides
                                  # of this arithmetic across two tickets: three of its labels
                                  # were credited to `runs` by #33, #61 and #93, and the other
                                  # seven come off `NotBuilt` here without one of them joining
                                  # them. That is why the term is spelled `MENU_GAPS` and why
                                  # there is no matching addition below: seven rows moved and
                                  # `counted["runs"]` does not change.
                                  #
                                  # **`+ len(COMMANDS_LANDED_501)` as of
                                  # [#501](https://github.com/aseeber/PyFiji/issues/501)**, and
                                  # the second term is a repair rather than a new subtraction:
                                  # `Close` and `Close All` left `MENU_GAPS` for `MENU_ROWS`
                                  # without re-entering `NotBuilt`, so the one `len()` above
                                  # stopped counting two rows it is about. That is the cost of
                                  # the spelling the paragraph above chose — a `MENU_GAPS`
                                  # term measures a *bucket* where every other term here
                                  # measures a *class*, and a bucket empties under a landing.
                                  - len(commands.MENU_GAPS)
                                  - len(COMMANDS_LANDED_501)
                                  # **`- RANK_FILTERS_ROWS` as of
                                  # [#328](https://github.com/aseeber/PyFiji/issues/328)**,
                                  # ten rows off `NotBuilt` and nine onto `runs`. The largest
                                  # *built* term this arithmetic has taken — `IMAGE_MATH_ROWS
                                  # _307` is bigger at seventeen and split 14/3, and
                                  # `SIMPLE_COMMANDS_ROWS` bigger still and split 4/20. Nine of
                                  # ten is the best ratio any class has posted here, and the
                                  # tenth is a widget rather than a corner of ij1.
                                  - RANK_FILTERS_ROWS
                                  # **`- ANALYZER_ROWS - len(ANALYZER_POPUP_ROWS)` as of
                                  # [#327](https://github.com/aseeber/PyFiji/issues/327)**,
                                  # five rows off `NotBuilt` and two onto `runs`. The term
                                  # that needs the popup addend, because
                                  # `ij.plugin.filter.Analyzer` draws `Measure` twice and
                                  # answers both from one registry entry.
                                  - ANALYZER_ROWS - len(ANALYZER_POPUP_ROWS)
                                  # **`- HOTKEYS_ROWS` as of
                                  # [#306](https://github.com/aseeber/PyFiji/issues/306)**,
                                  # seven rows off `NotBuilt`, three onto `runs` and four onto
                                  # `NeedsMechanism`. The first term here whose class declares
                                  # `MENU_ANY_ARGUMENT` since that declaration existed, so it
                                  # is the first that cannot be spelled as two `len()`s — see
                                  # the constant.
                                  - HOTKEYS_ROWS
                                  # **`- FFT_ROWS` as of
                                  # [#324](https://github.com/aseeber/PyFiji/issues/324)**,
                                  # five rows off `NotBuilt`, three onto `runs` and two onto
                                  # `NeedsMechanism`, and the split is the inverse of what its
                                  # ticket's `silent` column implied: the one row that moved
                                  # nothing on either specimen is one of the two that refuse.
                                  # See the constant.
                                  - FFT_ROWS
                                  # **`- len(profiler.MENU_GAPS)` as of
                                  # [#325](https://github.com/aseeber/PyFiji/issues/325)**,
                                  # two rows off `NotBuilt` and **none** onto `runs`, so
                                  # there is no matching addition below and
                                  # `counted["runs"]` does not change. The third
                                  # `MENU_GAPS` term here after #294's and #305's, and
                                  # the one that shows what that spelling is *for*:
                                  # `new_plugin` had nine rows on one mechanism and
                                  # `commands` seven beside three rows already running,
                                  # and this has two rows on two mechanisms **neither of
                                  # which it declared** -- #290's and #327's. A class can
                                  # leave `NotBuilt` entire without costing the
                                  # mechanism vocabulary anything.
                                  #
                                  # **Spelled over both tables since
                                  # [#502](https://github.com/aseeber/PyFiji/issues/502)**,
                                  # which moved `Plots...` from the gap table to
                                  # `MENU_ROWS`. The term is *rows off `NotBuilt`* and that
                                  # is two whichever table holds them, so reading only the
                                  # gaps made the arithmetic sensitive to a bucket change
                                  # it is not about. The matching addition below moved
                                  # instead, which is where a row starting to run belongs.
                                  - (len(profiler.MENU_GAPS) + len(profiler.MENU_ROWS))
                                  # **`- ROI_DEFAULTS_ROWS - len(ROI_DEFAULTS_POPUP_ROWS)`
                                  # as of
                                  # [#302](https://github.com/aseeber/PyFiji/issues/302)**,
                                  # two rows off `NotBuilt` and none onto `runs` — the fourth
                                  # `MENU_GAPS` term here, and the first that needs a popup
                                  # addend *and* has no matching addition below. #325's term
                                  # is the nearest shape and it was one label at one path;
                                  # #327's is the other half and its label runs nowhere
                                  # either. So this is the arithmetic's first term where a
                                  # class leaves `NotBuilt` entire, refuses at the row, and
                                  # is drawn twice.
                                  - ROI_DEFAULTS_ROWS
                                  - len(ROI_DEFAULTS_POPUP_ROWS)
                                  # **`- len(window_organizer.MENU_ROWS)` as of
                                  # [#326](https://github.com/aseeber/PyFiji/issues/326)**,
                                  # four rows off `NotBuilt` and **four** onto `runs`, so the
                                  # term is the same `len` on both sides. `- len(zoom.MENU_ROWS)`
                                  # is the same shape and the only other one here — eight of
                                  # eight where this is four of four — which is worth saying
                                  # because #328's nine of ten was written up as the best ratio
                                  # any class had posted and it was not: `Zoom` had posted a
                                  # whole one two tickets earlier. What this class adds beside
                                  # `Zoom` is the size of its file: 189 lines transcribed
                                  # entire, against a `Zoom` whose unreached arms are named
                                  # rather than built.
                                  - len(window_organizer.MENU_ROWS)
                                  # **`- len(printer.MENU_GAPS)` as of
                                  # [#308](https://github.com/aseeber/PyFiji/issues/308)**,
                                  # two rows off `NotBuilt` and none onto `runs` — the fifth
                                  # `MENU_GAPS` term, and #325's shape with the vocabulary
                                  # arithmetic reversed. There a class left `NotBuilt` entire
                                  # on two mechanisms **neither of which it declared**; here it
                                  # leaves entire on two it declares **both** of, which is the
                                  # only combination of those two facts this arithmetic has not
                                  # already had. Both are `File`'s, so no popup addend: this
                                  # class draws each of its labels once.
                                  #
                                  # **Spelled over both tables since
                                  # [#502](https://github.com/aseeber/PyFiji/issues/502)**,
                                  # for the reason `profiler`'s term above gives: `Page
                                  # Setup...` runs now and the count of rows this class
                                  # took off `NotBuilt` is unchanged at two.
                                  - (len(printer.MENU_GAPS) + len(printer.MENU_ROWS))
                                  # **`- len(edm.MENU_ROWS)` as of
                                  # [#351](https://github.com/aseeber/PyFiji/issues/351)**,
                                  # four rows off `NotBuilt` and four onto `runs` — the third
                                  # term of that shape after `zoom` and `window_organizer`,
                                  # and the first of the three whose class does real
                                  # arithmetic. What made it available is in the reference
                                  # rather than in the class: all four cells are `THREW` at
                                  # one guard, so the rows' measured behaviour is 8 lines of
                                  # `setup` and the 280 lines under it are graded by the
                                  # javadoc's own error bound instead.
                                  - len(edm.MENU_ROWS)
                                  # **`- len(binner.MENU_ROWS)` as of
                                  # [#353](https://github.com/aseeber/PyFiji/issues/353)**,
                                  # one row off `NotBuilt` and one onto `runs` — the fourth
                                  # term of that shape after `zoom`, `window_organizer` and
                                  # `edm`, and the first of the four that had to build
                                  # something outside its own class to get there. What
                                  # `Bin...` needs beyond the bin is three statements of
                                  # `ImagePlus.setProcessor2` that `set_stack` had never
                                  # carried, and the third of them is a method on all three
                                  # implementations of #295's window protocol. The class
                                  # itself is forty lines of arithmetic; the row was not.
                                  - len(binner.MENU_ROWS)
                                  # **`- UTILITIES_ROWS_321` as of
                                  # [#321](https://github.com/aseeber/PyFiji/issues/321)**,
                                  # eight rows off `NotBuilt`, one onto `runs` and seven onto
                                  # `NeedsMechanism` — and the first term here that is a
                                  # **submenu** rather than a class, so it is the first whose
                                  # `len()`s come out of eight different files. See the
                                  # constant. No popup addend: three of the eight are drawn on
                                  # the image popup too (`Control Panel...`,
                                  # `Monitor Memory...`, `Find Commands...`) and this tier has
                                  # no install, so the twelve popup rows are absent — which is
                                  # `test_a_popup_row_whose_label_is_built_is_not_counted_as_running`'s
                                  # premise and the reason the addend the class terms above
                                  # needed is not needed here.
                                  - UTILITIES_ROWS_321
                                  # **`- len(contrast_enhancer.MENU_ROWS)` as of
                                  # [#358](https://github.com/aseeber/PyFiji/issues/358)**,
                                  # one row off `NotBuilt` and one onto `runs` — the fourth
                                  # term of that shape and the **smallest**, which is what
                                  # makes it worth a comment. A one-row term says the ticket
                                  # unit did its job: `ij.plugin.ContrastEnhancer` earned a
                                  # class ticket for a single row because the row is
                                  # specimen-dependent, and the two modules it took have no
                                  # second row to amortise over. The class also *retires* an
                                  # absence one module over (`rank_filters`' `stretch`), and
                                  # that retirement moves nothing here: `Variance...` and
                                  # `Top Hat...` were `runs` all along, because #328 put the
                                  # absence at the site rather than in `MENU_GAPS`.
                                  - len(contrast_enhancer.MENU_ROWS)
                                  # **`- len(lut_loader.MENU_ROWS)` as of
                                  # [#372](https://github.com/aseeber/PyFiji/issues/372)**,
                                  # fourteen rows off `NotBuilt` and **fourteen** onto
                                  # `runs` — the sixth term of that shape after `zoom`,
                                  # `window_organizer`, `edm`, `binner` and
                                  # `contrast_enhancer`, and by six rows the **largest**
                                  # of them. `- len(zoom.MENU_ROWS)`' eight was the widest
                                  # whole-class move this arithmetic had; a class whose
                                  # thirteen palette rows are one `if`-ladder over one
                                  # argument is what beat it, and the fourteenth row shares
                                  # the ladder's own file reader.
                                  #
                                  # It is **not** the largest term here: `IMAGE_MATH_ROWS
                                  # _307`'s seventeen is, and it credits fourteen to `runs`
                                  # too — the same fourteen running rows out of one module,
                                  # three tickets earlier. What this term has that #307's
                                  # does not is the equality on both sides.
                                  #
                                  # Worth reading against `- UTILITIES_ROWS_321`'s eight,
                                  # which is the same size in rows and the opposite in
                                  # vocabulary: seven of those eight went onto
                                  # `NeedsMechanism` and cost a mechanism name, and all
                                  # fourteen of these run and cost none.
                                  - len(lut_loader.MENU_ROWS)
                                  # **`- len(resizer.MENU_ROWS)` as of
                                  # [#377](https://github.com/aseeber/PyFiji/issues/377)**,
                                  # two rows off `NotBuilt` and **two** onto `runs` — the
                                  # seventh term of that shape, and the second whose rows are
                                  # in **two different menus** after #372's `lut_loader`:
                                  # `Image ▸ Crop` and `Image ▸ Adjust ▸ Size...`, which is
                                  # why the ticket was keyed by the class (`ticket_key`'s
                                  # spanning clause) and not by a submenu.
                                  #
                                  # Worth reading against `- len(binner.MENU_ROWS)`, which is
                                  # the nearest neighbour in kind: both classes resize pixels
                                  # and both had to build something outside themselves to get
                                  # here. `Bin...` needed three statements of `setProcessor2`;
                                  # these two needed `ImageProcessor.resize` in all its arms,
                                  # `DownsizeTable`, `FloatProcessor.downsize`,
                                  # `StackProcessor.resize`, `RoiScaler.scale`,
                                  # `Overlay.scale`, `Undo.saveOverlay` and
                                  # `ImagePlus.okToDeleteRoi` — eight, and the two rows'
                                  # recorded cells reach exactly one of the eight, because
                                  # both of them resize a selection to its own size.
                                  - len(resizer.MENU_ROWS)
                                  # **`- IMPORT_ROWS_331` as of
                                  # [#331](https://github.com/aseeber/PyFiji/issues/331)**,
                                  # seven rows off `NotBuilt`, three onto `runs` and four onto
                                  # `NeedsMechanism` — the second **submenu** term here after
                                  # `UTILITIES_ROWS_321`'s eight, and the same shape with the
                                  # split reversed: seven of #321's eight refused and cost a
                                  # mechanism name, and four of these seven refuse and cost
                                  # none. See the constant.
                                  #
                                  # No popup addend: not one of the seven is drawn twice, which
                                  # is what a `File` submenu looks like — the popup rows are
                                  # `Image`'s and `<roipopup>`'s.
                                  - IMPORT_ROWS_331
                                  # **`- len(stack_editor.MENU_ROWS)
                                  # - len(stack_editor.MENU_GAPS)` as of
                                  # [#388](https://github.com/aseeber/PyFiji/issues/388)**,
                                  # three rows off `NotBuilt`, two onto `runs` and one onto
                                  # `NeedsMechanism` — and it is the **first class term here
                                  # spelled as two `len()`s of its own module**. Every earlier
                                  # class either left `NotBuilt` on one side only (`zoom`,
                                  # `binner`, `resizer` onto `runs`; `printer`, `profiler`
                                  # onto `NeedsMechanism`) or was a *submenu* constant
                                  # gathering several files (`UTILITIES_ROWS_321`,
                                  # `IMPORT_ROWS_331`). `commands` is the near miss and it is
                                  # the other way round: that class already had a `MENU_ROWS`
                                  # from three earlier tickets, so #305 added the `MENU_GAPS`
                                  # term alone.
                                  #
                                  # The split was not about the class. `Add Slice` and
                                  # `Delete Slice` move one slice through `setStack`;
                                  # `Stack to Images` opens a window per slice and closes the
                                  # source's, and it was the close it could not have. So the
                                  # boundary this class straddled was a **window** one, and the
                                  # two rows already behind `ij.gui.ImageWindow.close` were
                                  # `commands.MENU_GAPS`' — which is why two terms of this
                                  # arithmetic named one mechanism from two files.
                                  #
                                  # **And the second `len()` is gone at
                                  # [#501](https://github.com/aseeber/PyFiji/issues/501)**,
                                  # which built that window teardown and the seventy lines
                                  # above it, so the module declares no `MENU_GAPS` at all and
                                  # all three rows sit in `MENU_ROWS`. This is the first term
                                  # here to go back from two `len()`s to one, and the total is
                                  # unmoved by it: what the pair counted was the class's three
                                  # rows leaving `NotBuilt`, and where they land afterwards is
                                  # the partition's question rather than this subtraction's.
                                  - len(stack_editor.MENU_ROWS)
                                  # **`- IMAGE_COLOR_ROWS_335` as of
                                  # [#335](https://github.com/aseeber/PyFiji/issues/335)**,
                                  # six rows off `NotBuilt`, three onto `runs` and three onto
                                  # `NeedsMechanism` — the **third submenu** term here after
                                  # `UTILITIES_ROWS_321`'s eight and `IMPORT_ROWS_331`'s
                                  # seven, and the first of the three to split its rows down
                                  # the middle. #321 refused seven of eight and #331 four of
                                  # seven; this one is three of six.
                                  #
                                  # It is also the first submenu term whose `len()`s come out
                                  # of **exactly as many files as there are rows**: six
                                  # classes, six labels, no class drawn twice and no class
                                  # answering two labels. #331's seven came from seven files
                                  # and #321's eight from eight, so the property is not new;
                                  # what is new is that the submenu is `Image ▸ Color`, whose
                                  # name suggests one subject, and the six classes share
                                  # nothing but it.
                                  #
                                  # See the constant for why the split is the reference's and
                                  # not the classes'.
                                  - IMAGE_COLOR_ROWS_335
                                  # **`- len(hyper_stack_maker.MENU_ROWS)` as of
                                  # [#370](https://github.com/aseeber/PyFiji/issues/370)**,
                                  # two rows off `NotBuilt` and **both onto `runs`** — so
                                  # there is no `MENU_GAPS` half to this term, which is the
                                  # first class term since `binner`'s to have none.
                                  #
                                  # The two rows are in two different submenus — `File ▸ New`
                                  # and `Image ▸ Hyperstacks` — and that is why one `len()`
                                  # of one module stands where a submenu constant would
                                  # otherwise: ADR 0014's unit puts a class that spans
                                  # submenus in one ticket, and this is what that looks like
                                  # in the arithmetic.
                                  - len(hyper_stack_maker.MENU_ROWS)
                                  # **`- BATCH_ROWS_340` as of
                                  # [#340](https://github.com/aseeber/PyFiji/issues/340)**,
                                  # four rows off `NotBuilt` and **none** onto `runs` — the
                                  # fourth **submenu** term here and the first of the four
                                  # with no matching addition below. #321 refused seven of
                                  # eight, #331 four of seven and #335 three of six; this one
                                  # refuses four of four, which is the end of that sequence
                                  # rather than a new shape.
                                  #
                                  # It is also the first submenu term whose `len()`s come out
                                  # of **fewer files than it has rows** — three, because
                                  # `ij.plugin.BatchProcessor` answers two labels one argument
                                  # apart. See the constant.
                                  - BATCH_ROWS_340
                                  # **`- SELECTION_ROWS_314` as of
                                  # [#314](https://github.com/aseeber/PyFiji/issues/314)**,
                                  # four rows off `NotBuilt` and **three** onto `runs` — the
                                  # fifth **submenu** term, and the inverse of the one above
                                  # it: #340 refused four of four and this refuses one of
                                  # four. The matching addition is
                                  # `SELECTION_ROWS_314_RUN`.
                                  #
                                  # Four files for four rows, which is #331's and #335's
                                  # shape and not #340's — and here that is a fact about the
                                  # *ticket unit* rather than about the classes: the twenty
                                  # rows of this submenu that one class does answer are
                                  # `ij.plugin.Selection`'s own ticket, so what is left is
                                  # four classes with one row each. See the constant.
                                  - SELECTION_ROWS_314
                                  # **`- len(stack_reverser.MENU_ROWS)` as of
                                  # [#391](https://github.com/aseeber/PyFiji/issues/391)**,
                                  # two rows off `NotBuilt` and **both onto `runs`**, so
                                  # there is no `MENU_GAPS` half — the second class term
                                  # since `binner`'s with none, after
                                  # `hyper_stack_maker`'s two terms above.
                                  #
                                  # The two rows are in two different submenus —
                                  # `Image ▸ Stacks ▸ Tools ` and `Image ▸ Transform` — which
                                  # is `hyper_stack_maker`'s shape, and one thing more that
                                  # that term did not have: **both props entries are bare
                                  # class names** (`IJ_Props.txt:181`, `:194`), so the two
                                  # labels reach one argument rather than two — as
                                  # `hyper_stack_maker`'s do, and unlike `resizer`'s `""`
                                  # and `crop`. So this is a single behaviour the menu draws
                                  # twice, and the reference says so rather than the source:
                                  # the two rows' `after_a`, `after_b` and
                                  # `cell-reproducibility.tsv` fingerprint are all identical.
                                  - len(stack_reverser.MENU_ROWS)
                                  # **`- ADJUST_ROWS_316` as of
                                  # [#316](https://github.com/aseeber/PyFiji/issues/316)**,
                                  # four rows off `NotBuilt`, three onto `runs` and one onto
                                  # `NeedsMechanism` — the **sixth submenu** term, and it
                                  # repeats #314's 1-of-4 rather than extending the sequence
                                  # #321, #331, #335, #340 walked.
                                  #
                                  # What it adds is where the split falls: two of the four
                                  # rows are `PlugInFrame` subclasses whose constructor is
                                  # the command, and only one of the two refuses. See the
                                  # constant, and `docs/wayfinder/adjust-rows.md` §1.
                                  - ADJUST_ROWS_316
                                  # **`- ANALYZE_ROWS_301` as of
                                  # [#301](https://github.com/aseeber/PyFiji/issues/301)**,
                                  # four rows off `NotBuilt` and **none** onto `runs` —
                                  # the **seventh submenu** term and the second of the
                                  # seven with no matching addition below, after
                                  # `BATCH_ROWS_340`. The sequence those seven have
                                  # walked is 7-of-8, 4-of-7, 3-of-6, 4-of-4, 1-of-4,
                                  # 1-of-4 and now 4-of-4 again, which is enough
                                  # instances to say the ratio is a fact about the
                                  # submenu and not a trend.
                                  #
                                  # No popup addend: not one of the four is drawn twice,
                                  # which is what a top-level `Analyze` row looks like at
                                  # this tier — `Measure` is the menu's popup row and it
                                  # is `ANALYZER_ROWS`'.
                                  - ANALYZE_ROWS_301
                                  # **`- HYPERSTACK_ROWS_317` as of
                                  # [#317](https://github.com/aseeber/PyFiji/issues/317)**,
                                  # three rows off `NotBuilt`, one onto `runs` and two onto
                                  # `NeedsMechanism` — the **eighth submenu** term. The
                                  # sequence is now 7-of-8, 4-of-7, 3-of-6, 4-of-4, 1-of-4,
                                  # 1-of-4, 4-of-4 and 2-of-3.
                                  #
                                  # **The first of the eight built from fewer files than
                                  # rows**: two of the three are one class at two arguments,
                                  # and the module puts one argument in `MENU_ROWS` and the
                                  # other in `MENU_GAPS`. So the term takes three `len()`s
                                  # over two files, where every submenu term before it took
                                  # one per row or one fewer.
                                  - HYPERSTACK_ROWS_317
                                  # **`- ANALYZE_TOOLS_ROWS_329` as of
                                  # [#329](https://github.com/aseeber/PyFiji/issues/329)**,
                                  # three rows off `NotBuilt` and **none** onto `runs` — the
                                  # **ninth submenu** term and the third with no matching
                                  # addition below, after `BATCH_ROWS_340` and
                                  # `ANALYZE_ROWS_301`. The sequence is now 7-of-8, 4-of-7,
                                  # 3-of-6, 4-of-4, 1-of-4, 1-of-4, 4-of-4, 2-of-3 and 3-of-3.
                                  #
                                  # **The first term here whose rows all stop at the same
                                  # statement of the same superclass.** #316's had two
                                  # `PlugInFrame`s and refused one; this has three and refuses
                                  # three, at each constructor's `super(title)`. Three files
                                  # for three rows, no popup addend — `Analyze ▸ Tools` draws
                                  # each of its labels once — and no name to the mechanism
                                  # vocabulary. See the constant.
                                  - ANALYZE_TOOLS_ROWS_329
                                  # **`- len(substack_maker.MENU_ROWS)` as of
                                  # [#393](https://github.com/aseeber/PyFiji/issues/393)**,
                                  # two rows off `NotBuilt` and **both onto `runs`**, so
                                  # there is no `MENU_GAPS` half — the third class term with
                                  # none, after `binner`'s and `stack_reverser`'s.
                                  #
                                  # `stack_reverser`'s shape repeated, down to the bare props
                                  # entries (`IJ_Props.txt:176`, `:189`): two submenus, one
                                  # argument, one behaviour the menu draws twice. What it
                                  # adds is a **stronger witness** than that term had —
                                  # `cell-reproducibility.tsv:201`/`:212` give both rows one
                                  # `run_one_digest`, `cecdad65557b88e0`, which is the whole
                                  # observable agreeing in a second JVM rather than the three
                                  # keys a cell names.
                                  #
                                  # **And the second label names the arm the module refuses.**
                                  # `Image ▸ Hyperstacks ▸ Make Subset...` is
                                  # `ij.plugin.SubstackMaker` too, and `run:37` hands every
                                  # hyperstack and every composite to
                                  # `ij.plugin.SubHyperstackMaker`, which is not transcribed.
                                  # Both rows are still `runs` for `Color Threshold...`'s
                                  # reason (#316): the refusal is inside a built row, and a
                                  # `MENU_GAPS` entry would turn away the plain stack both
                                  # committed cells are taken on.
                                  - len(substack_maker.MENU_ROWS)
                                  # **`- MACROS_ROWS_320` as of
                                  # [#320](https://github.com/aseeber/PyFiji/issues/320)**,
                                  # three rows off `NotBuilt`, one onto `runs` and two onto
                                  # `NeedsMechanism` — the **tenth submenu** term. The
                                  # sequence is now 7-of-8, 4-of-7, 3-of-6, 4-of-4, 1-of-4,
                                  # 1-of-4, 4-of-4, 2-of-3, 3-of-3 and 1-of-3.
                                  #
                                  # **The first submenu term whose running row comes from a
                                  # module that was already in the tree.** Every earlier one
                                  # counted `len()`s of files its own ticket wrote;
                                  # `macro_installer` has been here since #65 with `install`
                                  # transcribed and no row registered, because its one caller
                                  # was `menus.install_startup_macro_set` at boot. So this
                                  # term's `MENU_ROWS` is a declaration added to an old file
                                  # rather than a new file's, and the ticket's cost was three
                                  # methods — `run`, `show_dialog`, `open_file`.
                                  #
                                  # No popup addend: `Record...` is drawn twice (`<popup>`
                                  # has it at idx 9) and the second path is not in this
                                  # bucket at all — `classify_row` files every `<popup>` row
                                  # under *the popup installer's* before it looks at the
                                  # table, so a `MENU_GAPS` entry keyed by label answers two
                                  # paths and moves one count.
                                  - MACROS_ROWS_320
                                  # **`- len(binary.MENU_ROWS)` as of
                                  # [#412](https://github.com/aseeber/PyFiji/issues/412)**,
                                  # **nine** rows off `NotBuilt` and all nine onto `runs` —
                                  # the largest single class term this expression has, and
                                  # the fourth with no `MENU_GAPS` half after `binner`'s,
                                  # `stack_reverser`'s and `substack_maker`'s.
                                  #
                                  # **Nine rows and eighteen measured cells, not one of which
                                  # contains a pixel the class wrote.** Eight of the nine
                                  # `THREW` on both specimens and they threw in two different
                                  # places: the 16-bit arm never reaches this class at all
                                  # (`PlugInFilterRunner`'s type check against
                                  # `DOES_8G|DOES_8C`), and the 8-bit arm stops one method
                                  # later at `showDialog:82`'s `isBinary()`. The ninth,
                                  # `Options...`, is the only `OK` and its whole effect is
                                  # `prefs=(+.binary.count=1)`. So the term is nine and the
                                  # evidence behind it is guards — `edm.MENU_ROWS`' shape one
                                  # class over, and the same answer: the far side of the
                                  # guard is one `Convert to Mask` away, so the rows are
                                  # answered by transcribing the class.
                                  #
                                  # `UNBUILT_ARMS` is untouched even though this is a
                                  # nine-argument dispatch, because every one of the nine
                                  # arms is built. What the class refuses it refuses below
                                  # the row, in `byte_processor.filter_`'s five unread filter
                                  # types — which back `Process ▸ Smooth`, `Sharpen` and
                                  # `Find Edges`, three other tickets' rows, and which no
                                  # argument of *this* class can reach.
                                  - len(binary.MENU_ROWS)
                                  # **`- len(compiler.MENU_GAPS)` as of
                                  # [#356](https://github.com/aseeber/PyFiji/issues/356)**,
                                  # two rows off `NotBuilt` and **none** onto `runs` — the
                                  # sixth `MENU_GAPS`-only term after `new_plugin`'s,
                                  # `commands`', `profiler`'s, `ROI_DEFAULTS_ROWS`' and
                                  # `printer`'s, and the first whose class leaves `NotBuilt`
                                  # entire on two mechanisms of which it declares **one**.
                                  # #325's class declared neither of its two and #308's
                                  # declared both; this one is the remaining combination, and
                                  # the name it adds (`ij.gui.MultiLineLabel`) is a component
                                  # `ij1/generic_dialog.py` had carried as a named absence
                                  # since #167 with no row waiting on it.
                                  #
                                  # **Both rows refuse and the class is transcribed whole**,
                                  # which is why the term has no `MENU_ROWS` half to pair
                                  # with: `showDialog` runs end to end under macro options
                                  # and writes the preference the reference measured, and it
                                  # is the *layout* of its own dialog that no click can get
                                  # past. `ij1/fft.py`'s ruling, one class over.
                                  #
                                  # The class's third props row, `Plugins ▸ Compile and
                                  # Run...`, is not in this term and never was: the install
                                  # answers it from `sc.fiji.compat`, so
                                  # `command_survey.backlog_rows`' scope floor drops it and it
                                  # is `NotBuilt` here without being anybody's work.
                                  # **`- len(compiler.MENU_ROWS)` joins it as of
                                  # [#495](https://github.com/aseeber/PyFiji/issues/495)**,
                                  # the same split one class over and in its smallest form:
                                  # `Edit...` runs and `Compiler...` does not, so this
                                  # class's two rows are one term each. `new_plugin`'s entry
                                  # above is the six-and-three version of the same move, and
                                  # the two landed together because both rows were behind
                                  # `ij.plugin.frame.Editor`.
                                  - len(compiler.MENU_GAPS)
                                  - len(compiler.MENU_ROWS)
                                  # [#319](https://github.com/aseeber/PyFiji/issues/319)'s
                                  # two, and they are two *modules* of one row each rather
                                  # than one module of two: `Image ▸ Properties...` and
                                  # `Image ▸ Show Info...` are different classes that happen
                                  # to share a submenu, which is what the submenu x tier
                                  # ticket unit is for.
                                  #
                                  # **The first of the two spells `MENU_ROWS` as of
                                  # [#525](https://github.com/aseeber/PyFiji/issues/525)**,
                                  # which built `GenericDialog.addToSameRow` and moved
                                  # `Properties...` to `runs`. The term stays a subtraction
                                  # of the same size and the row is added back under `runs`
                                  # below, so this line is where #319's pair stops being a
                                  # pair: two modules of one row each, and now two *buckets*
                                  # as well.
                                  - len(image_properties.MENU_ROWS)
                                  - len(image_info.MENU_GAPS)
                                  # [#380](https://github.com/aseeber/PyFiji/issues/380)'s
                                  # three, and they are one module of three rows — the
                                  # mirror of the pair above. All three are
                                  # `ij.plugin.ScreenGrabber` at three arguments, so the
                                  # class is the unit here where the submenu was there.
                                  - len(screen_grabber.MENU_GAPS)
                                  # **[#352](https://github.com/aseeber/PyFiji/issues/352)'s
                                  # two, and they are two modules of one row each** — #319's
                                  # shape, one submenu over. `Process ▸ FFT ▸ FD Math...` is
                                  # `ij.plugin.FFTMath` and `Custom Filter...` is
                                  # `ij.plugin.filter.FFTCustomFilter`, different classes that
                                  # share a submenu and a tier.
                                  #
                                  # **The ticket's third row costs this term nothing and moves
                                  # the one above `- len(profiler.MENU_GAPS)` by one.** `FFT`
                                  # was `fft.MENU_GAPS`' first entry and is now in
                                  # `fft.MENU_ROWS` and `fft.BUILT_LABELS`, so `FFT_ROWS`
                                  # — a sum of the two `len()`s — is unchanged at five and
                                  # `+ len(fft.BUILT_LABELS)` below goes three to four on its
                                  # own. That is the arithmetic's first row to cross from
                                  # `NeedsMechanism` to `runs` inside a class already counted,
                                  # and it is spelled as two `len()`s precisely so that it
                                  # needs no term of its own.
                                  - len(fft_math.MENU_ROWS)
                                  - len(fft_custom_filter.MENU_ROWS)
                                  # **[#333](https://github.com/aseeber/PyFiji/issues/333)'s
                                  # two, and they are #319's and #352's shape a third time**
                                  # — two modules of one row each, sharing `File ▸ Save As`
                                  # and the invariant tier. What is new is on the other side
                                  # of the arithmetic: **neither row costs a mechanism name**,
                                  # so this is the first pair here whose two terms leave
                                  # `MECHANISM_NAMES` where they found it. #319's pair added
                                  # `GenericDialog.addToSameRow`, #352's removed
                                  # `ij.process.FHT`, and these two join
                                  # `IJ.getDirectory's unbuilt arms` and `a non-image
                                  # top-level window`, both of which have had rows behind
                                  # them for tickets.
                                  #
                                  # **`stack_writer.MENU_GAPS` became `MENU_ROWS` with
                                  # [#500](https://github.com/aseeber/PyFiji/issues/500)**,
                                  # which falsified the sentence directly above: one of the
                                  # two names this pair was said to leave alone --
                                  # `IJ.getDirectory's unbuilt arms` -- is retired, and the
                                  # row runs. The **term** is unchanged in value and changed
                                  # in table, which is the distinction this expression is
                                  # written to show: `NotBuilt` does not care which side of
                                  # a module's declaration a row sits on, only that the
                                  # module claims it. A spelling that had been a `MENU_GAPS`
                                  # for a `File > Save As` row since #333 is now the only
                                  # `MENU_ROWS` of a one-row module.
                                  - len(stack_writer.MENU_ROWS)
                                  # **And its sibling followed with
                                  # [#528](https://github.com/aseeber/PyFiji/issues/528)**, so
                                  # #333's pair is now two `MENU_ROWS` and the paragraph above
                                  # holds for the *second* of the two names it said the pair
                                  # left alone: `a non-image top-level window` keeps its entry
                                  # with twenty labels under it, and the row behind this term
                                  # runs. Both terms unchanged in value, both changed in
                                  # table, two tickets apart — which is the clearest case this
                                  # expression has that it measures a module's *claim* and not
                                  # a row's verdict.
                                  - len(text_writer.MENU_ROWS)
                                  # **[#336](https://github.com/aseeber/PyFiji/issues/336)'s
                                  # two, and they are the first pair of this shape to land on
                                  # **different sides**.** #319's, #352's and #333's were each
                                  # two modules of one row each sharing a submenu and a tier,
                                  # and each pair went the same way — both refusing or both
                                  # running. `Image ▸ Stacks ▸ Tools  ▸ Insert...` refuses and
                                  # `Montage to Stack...` runs, so this is the only term here
                                  # spelled as one `MENU_GAPS` and one `MENU_ROWS` from two
                                  # different files.
                                  #
                                  # **The split is not about the classes and it is not about
                                  # the submenu.** Both rows' measured cells are a refusal ij1
                                  # itself wrote, one statement into `run`, on a guard neither
                                  # class had to think about. What differs is which notice
                                  # call the author reached for: `ij.plugin.StackMaker` used
                                  # `IJ.error`, which is a stored message, a log line and a
                                  # `Macro.abort` and which `ij1/ij.py` has; `ij.plugin
                                  # .StackInserter` used `IJ.showMessage`, which `ij.py`
                                  # ruled has no stand-in. So the arithmetic splits on one
                                  # line of ij1 and on nothing else.
                                  #
                                  # **It was one line of ij1 and not that one, and
                                  # [#509](https://github.com/aseeber/PyFiji/issues/509)
                                  # collapsed the term.** `ij.py`'s ruling is about
                                  # `ij.gui.MessageDialog`; `IJ.showMessage` is a method with
                                  # an `ij==null` arm (`IJ.java:816-817`) the constructor
                                  # cannot have. Both rows run, so this is now two
                                  # `MENU_ROWS` halves and no `MENU_GAPS` one — the only term
                                  # here to have been spelled both ways.
                                  - len(stack_inserter.MENU_ROWS)
                                  - len(stack_maker.MENU_ROWS)
                                  # **`- len(images_to_stack.MENU_ROWS)` as of
                                  # [#337](https://github.com/aseeber/PyFiji/issues/337)**,
                                  # one row off `NotBuilt` and **one onto `runs`** — the
                                  # fifth class term with no `MENU_GAPS` half, after
                                  # `binner`'s, `stack_reverser`'s, `substack_maker`'s and
                                  # `binary`'s.
                                  #
                                  # It is `stack_maker`'s term one submenu over and for the
                                  # same one line of ij1: the arm both reference specimens
                                  # took is an `IJ.error`, which this port has. What it adds
                                  # is that the refusal is about a **count**, and the
                                  # precondition looks like it satisfies it — two image
                                  # windows are open and `ImagesToStack.java:62` counts only
                                  # the flat ones, of which there is one. So the term is a
                                  # row that runs by reproducing a refusal whose own evidence
                                  # is a sentence the log line does *not* carry; see
                                  # `docs/wayfinder/images-to-stack-rows.md` §2.
                                  - len(images_to_stack.MENU_ROWS)
                                  # **`- len(shadows.MENU_ROWS)` as of
                                  # [#433](https://github.com/aseeber/PyFiji/issues/433)**,
                                  # **nine** rows off `NotBuilt` and nine onto `runs` — the
                                  # largest single term this expression has ever taken, and
                                  # the sixth class term with no `MENU_GAPS` half.
                                  #
                                  # **Nine rows and one method.** Every term above it is a
                                  # class whose rows differ from each other; these nine
                                  # differ only in a nine-integer kernel, and eight of them
                                  # are two statements each. What the ticket actually cost
                                  # was the door underneath — `convolve3x3`, abstract at
                                  # `ImageProcessor.java:2259` with four overrides that
                                  # agree about which nine pixels they read and about
                                  # nothing else: the byte and short arms round and clamp,
                                  # the float arm multiplies by a float32 reciprocal and
                                  # does neither, and the RGB arm drops the rounding term
                                  # and leaves the border ring alone.
                                  #
                                  # So the term is a submenu bought with a *type* axis, and
                                  # the rows themselves are the cheapest nine here.
                                  - len(shadows.MENU_ROWS)
                                  # **`- len(filters.MENU_ROWS)` as of
                                  # [#427](https://github.com/aseeber/PyFiji/issues/427)**,
                                  # six rows off `NotBuilt` and six onto `runs` — and the
                                  # **first term here whose rows are in three different
                                  # submenus**, which is what #142's spanning clause is for.
                                  # `Edit ▸ Invert`, `Process ▸ Smooth`, `Sharpen`,
                                  # `Find Edges` and the two `Process ▸ Noise` rows.
                                  #
                                  # It is the term directly after `shadows`' for a reason a
                                  # reader should have: that ticket built `convolve3x3` and
                                  # could not reach its rounding term from any row of its
                                  # own submenu, because every `Shadows` kernel sums to 1.
                                  # `Sharpen`'s sums to **4**, so this is the term that made
                                  # `(sum + scale/2)/scale` live from a menu row for the
                                  # first time — and it cost the *other* 3x3 door as well,
                                  # `filter(int)`, whose four overrides disagree about how
                                  # many types there are.
                                  - len(filters.MENU_ROWS)
                                  # **`- len(filler.MENU_ROWS)` as of
                                  # [#426](https://github.com/aseeber/PyFiji/issues/426)**,
                                  # five rows off `NotBuilt` and five onto `runs`, and the
                                  # **second spanning term** after `filters`' — four rows in
                                  # `Edit` and one in `Analyze`, two submenus rather than
                                  # three.
                                  #
                                  # It is the term directly after `filters`' for the reason
                                  # that one followed `shadows`': those two bought the two
                                  # 3x3 doors, and this one bought the drawing. `Edit ▸ Draw`
                                  # is the first row in this expression whose answer is an
                                  # **outline** — `lineTo`'s stepped walk, `drawDot`'s two
                                  # disagreeing arms, and the float half of `PolygonFiller`
                                  # that had been a named absence since #107.
                                  - len(filler.MENU_ROWS)
                                  # **`- len(next_image_opener.MENU_GAPS)` as of
                                  # [#334](https://github.com/aseeber/PyFiji/issues/334)**,
                                  # one row off `NotBuilt` and **none** onto `runs` — the
                                  # seventh `MENU_GAPS`-only term after `new_plugin`'s,
                                  # `commands`', `profiler`'s, `ROI_DEFAULTS_ROWS`,
                                  # `printer`'s and `compiler`'s, and the **smallest term
                                  # this expression has ever taken from a class of its own**:
                                  # `File` has exactly one row left at the invariant tier.
                                  #
                                  # **What it adds is how far the row gets before it stops.**
                                  # Every earlier `MENU_GAPS`-only term refuses at or within
                                  # a statement or two of the class door — a window
                                  # constructor, a dialog layout, a text window. This one
                                  # lists a directory, sorts the names with a sorter the port
                                  # did not have, walks a ring to the next name, sniffs that
                                  # file's type, decodes a TIFF off disk and re-counts the
                                  # window list, and *then* meets the box. So the term is one
                                  # and the transcription behind it is two whole methods —
                                  # which is why `- UNBUILT_ARMS` does not move either: there
                                  # is one arm, and it is the one that refuses.
                                  - len(next_image_opener.MENU_GAPS)
                                  # [#315](https://github.com/aseeber/PyFiji/issues/315)'s
                                  # two, and they are the third shape this chain has seen:
                                  # two modules of one row each, like #319's pair, but the
                                  # unit is the **submenu** and the two classes are
                                  # unrelated — `ij.plugin.AboutBox` and
                                  # `ij.plugin.ImageJ_Updater`, which share `Help` and
                                  # nothing else.
                                  #
                                  # **The `about_box` term changed tables at
                                  # [#589](https://github.com/aseeber/PyFiji/issues/589) and
                                  # did not change value** — `MENU_GAPS` to `MENU_ROWS`,
                                  # one either way — which is the `imagej_updater` note
                                  # below happening a second time to the *other* half of
                                  # #315's pair, ten tickets later. Both of `Help`'s rows
                                  # have now crossed from `NeedsMechanism` to `runs` and
                                  # this expression has recorded neither, because it counts
                                  # rows that are not `NotBuilt` and both states are on the
                                  # same side of that line. A first draft of #589 deleted
                                  # the term instead and the sum went up by one: the row is
                                  # still accounted for, just from a different table.
                                  - len(about_box.MENU_ROWS)
                                  # **The `imagej_updater` term changed tables at
                                  # [#529](https://github.com/aseeber/PyFiji/issues/529) and
                                  # did not change value**, which is the one shape this
                                  # expression cannot show: it counts rows that are *not*
                                  # `NotBuilt`, and a row moving from `NeedsMechanism` to
                                  # `runs` is on the same side of that line both times. So
                                  # the term is still one and the landing is invisible here,
                                  # exactly as #89's `Tiff...` was invisible to the sum — the
                                  # three assertions under the partition are where a move
                                  # between non-`NotBuilt` buckets is visible, and
                                  # `tests/test_help_rows.py` is where this one is.
                                  - len(imagej_updater.MENU_ROWS)
                                  # **`- len(convolver.MENU_GAPS)` as of
                                  # [#413](https://github.com/aseeber/PyFiji/issues/413)**,
                                  # one row off `NotBuilt` and none onto `runs` — the eighth
                                  # `MENU_GAPS`-only term, and the **first to join a
                                  # mechanism another term here already names**.
                                  # `calibrator.MENU_GAPS` is inside `ANALYZE_ROWS_301` and
                                  # refuses at the same `GenericDialog.addTextAreas`, so this
                                  # is the first time this expression has taken a second row
                                  # for a widget it had already paid for once. Every earlier
                                  # gap term brought its mechanism with it.
                                  #
                                  # **And it is the term whose transcription is furthest from
                                  # its size.** #334's entry above claimed the record for
                                  # *how far a row gets before it stops*; this one stops at
                                  # the eighth statement of `showDialog` and is backed by 235
                                  # measured reference rows of arithmetic underneath it —
                                  # `convolve`, `convolveFloat1D`, `getScale` and two kernel
                                  # decoders, none of which a click can reach. So the term is
                                  # one, `- UNBUILT_ARMS` does not move, and neither number
                                  # is a reading of what landed.
                                  #
                                  # **The table changed at
                                  # [#562](https://github.com/aseeber/PyFiji/issues/562) and
                                  # the value did not**, which is `imagej_updater`'s shape
                                  # four terms up and the second instance of it — a row
                                  # moving from `NeedsMechanism` to `runs` is on the same
                                  # side of this expression's `NotBuilt` line both times. So
                                  # the clause above stands word for word and *"none of
                                  # which a click can reach"* is now false: the 235 measured
                                  # rows of arithmetic are what a click runs.
                                  - len(getattr(convolver, "MENU_GAPS", {}))
                                  - len(getattr(convolver, "MENU_ROWS", {}))
                                  # **`- len(salt_and_pepper.MENU_ROWS)` as of
                                  # [#432](https://github.com/aseeber/PyFiji/issues/432)**,
                                  # one row off `NotBuilt` and one onto `runs` — and the
                                  # **first term in this expression to empty a ticket key**.
                                  # `Process ▸ Noise` holds six rows: `filters`' two,
                                  # `rank_filters`' three and this one, and the only other
                                  # unanswered one is `Remove Outliers...` at the *invariant*
                                  # tier. So `Process ▸ Noise @ specimen-dependent` had
                                  # exactly this row in it, and `BACKLOG_GROUPS` and
                                  # `TICKETS_BY_SUBMENU` both fall with it where every term
                                  # above left their keys standing.
                                  #
                                  # It is also the smallest transcription this expression has
                                  # taken a row from — four methods and forty-four lines of
                                  # ij1 — and the largest *reference* per row: 185 measured
                                  # rows for one label, because the row draws from a
                                  # `java.util.Random` nothing can seed and the method it
                                  # draws through, `nextInt(int)`, is two arms and a retry
                                  # loop the menu chooses between by the selection's width.
                                  - len(salt_and_pepper.MENU_ROWS)
                                  # **`- len(command_lister.MENU_GAPS)` as of
                                  # [#338](https://github.com/aseeber/PyFiji/issues/338)**,
                                  # one row off `NotBuilt` and none onto `runs` — the ninth
                                  # `MENU_GAPS`-only term, and the **second to join a
                                  # mechanism another term here already names**, after
                                  # `convolver`'s. That one was the first of its kind and
                                  # this is a third label on *a non-image top-level window*,
                                  # which `- len(image_info.MENU_GAPS)` and
                                  # `UTILITIES_ROWS_321`'s `thread_lister` half already
                                  # carry — so the mechanism queue's largest entry grows and
                                  # `MECHANISM_NAMES` does not.
                                  #
                                  # **And it is the term whose refusal has the most measured
                                  # evidence behind what it is refusing.** #413's entry above
                                  # claimed the record for a transcription furthest from its
                                  # size, and its 235 reference rows are arithmetic a click
                                  # cannot reach. These are not: every one of
                                  # `command-lister-reference.tsv`'s `window` rows is a line
                                  # the refused window would have drawn, produced by ij1's
                                  # own `addShortcutsToVector` under `jjs`. So the term is
                                  # one, `- UNBUILT_ARMS` does not move, and the thing the
                                  # row waits on is a widget and nothing else.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` with
                                  # [#483](https://github.com/aseeber/PyFiji/issues/483)**,
                                  # which built the widget. The **term does not move** —
                                  # one row is one row whichever table declares it, and it
                                  # was off `NotBuilt` either way — and the row is now off
                                  # `NeedsMechanism` and onto `runs`, which is the only
                                  # term in this expression to have made that second move
                                  # after making the first in an earlier ticket. So a term
                                  # here can be paid twice, and the second payment is
                                  # invisible to the arithmetic: what it moves is the
                                  # mechanism queue, 132 -> 131, and `BACKLOG_ROWS` below.
                                  - len(command_lister.MENU_ROWS)
                                  # **`- len(scaler.MENU_ROWS)` as of
                                  # [#379](https://github.com/aseeber/PyFiji/issues/379)**,
                                  # one row off `NotBuilt` and one onto `runs`. The term is
                                  # one label and the transcription behind it is **two
                                  # commands**: `Create new window` decides whether
                                  # `Image ▸ Scale...` goes through `ImageProcessor.resize`
                                  # into a new image or through `ImageProcessor.scale` into
                                  # the one in front of it, and the two are different
                                  # methods with different arithmetic. So this is the first
                                  # term here whose row was already measured **twice** in
                                  # this tree before it was built: once by
                                  # `command-effects.tsv:216`, which took the in-place arm
                                  # because macro options untick the box, and once by
                                  # `recorded-defaults.md:108`, which caught the Recorder
                                  # emitting `create` and called the divergence *"the
                                  # largest"* of its twelve.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the one interpolation
                                  # the row refuses, `BICUBIC`, is a branch inside a built
                                  # label rather than an arm of a multi-label class, and it
                                  # is the absence `image_processor.resize` already names.
                                  - len(scaler.MENU_ROWS)
                                  # **`- len(stack_statistics.MENU_ROWS)` as of
                                  # [#392](https://github.com/aseeber/PyFiji/issues/392)**,
                                  # one row off `NotBuilt` and one onto `runs`. The term is
                                  # one label and the class behind it was **already here**:
                                  # `ij.process.StackStatistics` landed with #358 for
                                  # `ij.plugin.ContrastEnhancer`'s *Use stack histogram* box,
                                  # so this is the first term in this expression whose row
                                  # cost no algorithm at all. What it cost was one
                                  # conjunction — `image_statistics._limit_to_threshold` had
                                  # refused on the `LIMIT` bit where ij1 spends it on
                                  # `limitToThreshold && ip.isThreshold()`
                                  # (`StackStatistics.java:36`, `:168`, `:250`), and
                                  # `ij.plugin.Stack_Statistics` is the only class in 1.54p
                                  # that turns that bit on by itself.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the class backs one
                                  # label, so there is no second arm of it to be unbuilt.
                                  - len(stack_statistics.MENU_ROWS)
                                  # **`- len(gaussian_blur_3d.MENU_ROWS)` as of
                                  # [#366](https://github.com/aseeber/PyFiji/issues/366)**,
                                  # one row off `NotBuilt` and one onto `runs`. Its class is
                                  # two halves and only one of them was here: the x/y blur is
                                  # `ij.plugin.filter.GaussianBlur`, built with #87, and the
                                  # z blur goes through `ImageStack.getVoxels` and
                                  # `setVoxels`, **two methods this port did not have**. So
                                  # this term is the opposite of the one above it -- the row
                                  # cost no new algorithm and two new methods of a class that
                                  # had been here since #88.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the class backs one
                                  # label, so there is no second arm of it to be unbuilt.
                                  - len(gaussian_blur_3d.MENU_ROWS)
                                  # **`- len(rotator.MENU_GAPS)` as of
                                  # [#431](https://github.com/aseeber/PyFiji/issues/431)**,
                                  # and it is a `MENU_GAPS` term where every one above it is
                                  # a `MENU_ROWS` one: `Image ▸ Transform ▸ Rotate... ` came
                                  # off `NotBuilt` onto **`NeedsMechanism`**, not onto
                                  # `runs`. `showDialog:149` is `gd.addSlider`, and
                                  # `java.awt.Scrollbar` is in no row of
                                  # `docs/wayfinder/awt-peer-metrics.tsv`.
                                  #
                                  # What the ticket built is underneath the dialog:
                                  # `ImageProcessor.rotate`, four overrides and three
                                  # interpolation methods, with the bicubic gather `resize`
                                  # has named as an absence since #94. So the row's bucket
                                  # moved one step and the tree behind it moved a great deal
                                  # -- which is the distinction this arm and the
                                  # `NeedsMechanism` count below it exist to keep apart.
                                  - len(rotator.MENU_ROWS)
                                  # **`- len(background_subtracter.MENU_ROWS)` as of
                                  # [#411](https://github.com/aseeber/PyFiji/issues/411)**,
                                  # one row off `NotBuilt` and one onto `runs` — and it is
                                  # the term directly after a `MENU_GAPS` one for the
                                  # contrast: `Process ▸ Subtract Background...` opens a
                                  # dialog with six widgets and **not one of them is a
                                  # mechanism this port lacks**. `addNumericField` with a
                                  # units label, four `addCheckbox`, `addPreviewCheckbox`,
                                  # `addDialogListener` and `addHelp` are all built, so the
                                  # row runs where `Rotate... ` stopped at its second
                                  # statement.
                                  #
                                  # What the ticket cost is underneath the *RGB default*.
                                  # `run:138-139` sends a colour image through
                                  # `rollingBallBrightnessBackground` whenever *Separate
                                  # colors* is unticked, which is its static default, and
                                  # that method is `ColorProcessor.getHSB`, the grey
                                  # algorithm on the brightness byte, and `setHSB` — two
                                  # methods `ij1/converter.py` has named as absences since
                                  # #61, and under them `java.awt.Color`'s two HSB statics,
                                  # for which this JRE ships no source at all. So the term
                                  # is one and the tree behind it gained a module whose
                                  # subject is **not ij1** (ADR 0015), which is the third
                                  # after `awt_image` and `java_random`.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the class backs one
                                  # label, so there is no second arm of it to be unbuilt.
                                  - len(background_subtracter.MENU_ROWS)
                                  # **`- len(transformer.MENU_ROWS)` as of
                                  # [#446](https://github.com/aseeber/PyFiji/issues/446)**,
                                  # and it is the **largest single term this assertion has
                                  # gained since the backlog started shrinking**: four rows
                                  # off `NotBuilt` and four onto `runs`, from one
                                  # ninety-two-line class with no dialog of its own.
                                  #
                                  # It is worth the contrast with the `rotator.MENU_GAPS`
                                  # term eight lines up, because the two classes are
                                  # **adjacent in the same submenu**. `Rotate... ` stops at
                                  # `addSlider` and stays in the backlog naming a
                                  # `java.awt.Scrollbar`; these four ask nothing at all
                                  # except `IJ.setupDialog`'s *Process all N images?*, which
                                  # belongs to `ij.IJ` and already refuses there for the one
                                  # arm that needs a window. So `Image ▸ Transform` now
                                  # holds a mechanism-gated row beside four running ones,
                                  # and the group survives — which is what keeps
                                  # `BACKLOG_GROUPS` still.
                                  #
                                  # It does not move `- UNBUILT_ARMS` either: all four
                                  # labels are in `BUILT_LABELS`, so no arm of the class is
                                  # unbuilt. The one refusal in the module is
                                  # `rotate_overlay`, which `setup:19-20` leaves unreachable
                                  # on any image without an overlay.
                                  - len(transformer.MENU_ROWS)
                                  # **`- (len(writer.MENU_GAPS) - 1)` as of
                                  # [#449](https://github.com/aseeber/PyFiji/issues/449)**,
                                  # ten rows off `NotBuilt` and **none** onto `runs` — the
                                  # largest `MENU_GAPS`-shaped term here after #294's nine,
                                  # and the only one anywhere in this arithmetic that has to
                                  # subtract **one** from its own table. `Tiff...` has been
                                  # in `writer.MENU_GAPS` since #106, so ten of its eleven
                                  # entries are new and the eleventh was already out of this
                                  # bucket; spelling the term `len(...) - 1` rather than 10
                                  # keeps it derived, and the `- 1` is the row that went
                                  # first rather than an adjustment.
                                  #
                                  # What makes ten rows one term is that they are one gap.
                                  # All eleven arms of `FileSaver` open at `getPath`, so a
                                  # click on any of them meets `ij.io.SaveDialog` before it
                                  # meets `GifWriter` or `PNM_Writer` or a zip stream — and
                                  # the ten sentences this port shipped named those writers,
                                  # which is ADR 0018 §3's wrong gap. `- len(new_plugin
                                  # .MENU_GAPS)` is the nearest neighbour and the contrast
                                  # is that its nine rows had **no** second gap behind the
                                  # one they named; these ten do, and each sentence carries
                                  # it in its tail.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the module declares
                                  # no `MENU_ROWS` at all, so no arm of it is built and
                                  # none is an unbuilt arm of a built class.
                                  #
                                  # **The `- 1` moved to the other side at
                                  # [#482](https://github.com/aseeber/PyFiji/issues/482)**:
                                  # `Tiff...` is in `writer.MENU_ROWS` now, not in
                                  # `MENU_GAPS`, so the row that *went first* is the one the
                                  # second term counts. The value is the same eleven-minus-one
                                  # it always was and it is still derived; what changed is
                                  # which table holds the eleventh. That is the plainest
                                  # statement this arithmetic has of what #449 and #482 did
                                  # between them — one ticket moved ten rows onto the
                                  # chooser and the next moved all eleven off it, four of
                                  # them all the way to `runs`.
                                  - (len(writer.MENU_GAPS) + len(writer.MENU_ROWS) - 1)
                                  # **`- len(overlay_labels.MENU_GAPS)` as of
                                  # [#318](https://github.com/aseeber/PyFiji/issues/318)**,
                                  # one row off `NotBuilt` and none onto `runs` — the tenth
                                  # `MENU_GAPS`-only term, after `new_plugin`'s, `commands`',
                                  # `profiler`'s, `ROI_DEFAULTS_ROWS`, `printer`'s,
                                  # `compiler`'s, `next_image_opener`'s, `convolver`'s and
                                  # `command_lister`'s.
                                  #
                                  # **It is the first term here whose mechanism is neither a
                                  # widget nor a class but a decision of this project's own.**
                                  # `Image ▸ Overlay ▸ Labels...` stops at the first statement
                                  # of `showDialog`, which reads five properties ADR 0007 §6
                                  # declined when it made an image's overlay a plain list.
                                  # Every `MENU_GAPS`-only term above waits on something ij1
                                  # has and PyFiji has not built; this one waits on something
                                  # PyFiji decided not to have, and the sibling row under
                                  # `- len(overlay_commands.MENU_GAPS)` inside
                                  # `OVERLAY_COMMANDS_ROWS` writes the same five from a
                                  # dialog class instead.
                                  #
                                  # **`BACKLOG_ROWS` and `BACKLOG_GROUPS` do not move**, and
                                  # that is the term's whole character rather than an
                                  # omission: `NeedsMechanism` is inside `command_survey
                                  # .BACKLOG`, so the row is still in the backlog and
                                  # `Image ▸ Overlay @ invariant` still has it. What moves is
                                  # `cs.tickets`, because `destination_check` counts
                                  # `NeedsMechanism` as discharged in place.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the module declares no
                                  # `MENU_ROWS`, so it has no built class for an arm to be
                                  # unbuilt against.
                                  - len(overlay_labels.MENU_GAPS)
                                  # **`- len(contrast_adjuster.MENU_GAPS)` as of
                                  # [#451](https://github.com/aseeber/PyFiji/issues/451)**,
                                  # three rows, and it is the first `MENU_GAPS` term here
                                  # from a module that was **already in the package for
                                  # something it builds**. Every other one — #294's, #305's,
                                  # #333's, #318's — arrived with its file; `ij1/contrast_
                                  # adjuster.py` has been here since the first milestones
                                  # carrying `auto_range`, the arithmetic of the *Auto*
                                  # button. So this term takes three rows off `NotBuilt`
                                  # from a class the tree had already started, and what it
                                  # declines is the window that button sits in.
                                  #
                                  # **Three labels, one window**, which no earlier term here
                                  # can say: `ij.plugin.frame.ContrastAdjuster` is
                                  # `Brightness/Contrast...`, `Window/Level...` and
                                  # `Color Balance...` at three arguments, and its
                                  # `run(String)` re-titles a `java.awt.Dialog` its own
                                  # constructor built (`ContrastAdjuster.java:63-75`). The
                                  # nearest shape is `- len(commands.MENU_GAPS)` — seven
                                  # rows, one class, nothing joining `runs` — and the
                                  # difference is that those seven are seven subsystems and
                                  # these three are one object with three titles.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #318's reasons one term up: no
                                  # `MENU_ROWS`, so no built class for an arm to be unbuilt
                                  # against, and `NeedsMechanism` is inside
                                  # `command_survey.BACKLOG`.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#554](https://github.com/aseeber/PyFiji/issues/554)**,
                                  # which built the window all three rows named: they
                                  # **run**. It is the fourth swap of this shape after
                                  # #482's two and #539's, and the first where the module
                                  # also gains a `BUILT_LABELS` — all three labels are in
                                  # it, so the complement is empty and `UNBUILT_ARMS` is
                                  # still untouched. The term leaves `NotBuilt` by the same
                                  # three rows it left it by before, so only the attribute
                                  # moved; the matching `+` is on the `runs` side, where
                                  # #545's entry says it has to be.
                                  - len(contrast_adjuster.MENU_ROWS)
                                  # **`- len(unsharp_mask.MENU_ROWS)` as of
                                  # [#448](https://github.com/aseeber/PyFiji/issues/448)**,
                                  # one row off `NotBuilt` and one onto `runs`, and it is
                                  # the **smallest new class this arithmetic has ever
                                  # gained**: `ij.plugin.filter.UnsharpMask` is ninety-nine
                                  # lines and the one of them that is arithmetic is
                                  # `(snapshot - weight*blurred)/(1 - weight)`.
                                  #
                                  # The contrast worth drawing is with
                                  # `- len(background_subtracter.MENU_ROWS)` two dozen lines
                                  # up, because the two rows are in the same submenu and
                                  # both are `ExtendedPlugInFilter`s. That one cost 1,441
                                  # lines and a 6,856-colour sweep because it handles RGB
                                  # itself; this one declares `CONVERT_TO_FLOAT` and never
                                  # sees a `ColorProcessor` at all. One bit of the flag word
                                  # is the whole difference in what a row costs.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: the module declares
                                  # no `BUILT_LABELS`, so its one label is built entire.
                                  - len(unsharp_mask.MENU_ROWS)
                                  # **`- len(translator.MENU_GAPS)` as of
                                  # [#447](https://github.com/aseeber/PyFiji/issues/447)**,
                                  # one row off `NotBuilt` and onto **`NeedsMechanism`** —
                                  # `rotator.MENU_GAPS`' shape a hundred and fifty lines up,
                                  # and the second term here to name the same scrollbar.
                                  #
                                  # The pair is worth the line because it is the first time
                                  # this arithmetic has carried **two** terms waiting on one
                                  # `NotTranscribed` object: `rotator.MENU_GAPS` and this one
                                  # were both `generic_dialog.GenericDialog.SLIDER_ABSENT`
                                  # by identity, so a `Scrollbar` peer would move both of
                                  # these terms and no other, and `Image > Transform` would
                                  # go from four rows running to six in one commit.
                                  #
                                  # **[#545](https://github.com/aseeber/PyFiji/issues/545)
                                  # measured the peer and the prediction paid out exactly**:
                                  # both terms swapped `MENU_GAPS` for `MENU_ROWS` with the
                                  # total unmoved, and `Image > Transform` went four to six.
                                  # #331's arrangement again, and the first time it has paid
                                  # on a *pair* of terms predicted together by name.
                                  - len(translator.MENU_ROWS)
                                  # **`- len(paste_controller.MENU_ROWS)` as of
                                  # [#330](https://github.com/aseeber/PyFiji/issues/330)**,
                                  # one row off `NotBuilt` and onto `runs` — and it is the
                                  # **last** ij1-backed `ij.plugin.frame.PlugInFrame` row in
                                  # this bucket, which `tests/test_paste_controller.py` §6
                                  # derives: the other eight either run or wait on a named
                                  # mechanism. A class whose rows are all answered is not a
                                  # class whose rows all work, and that test says which.
                                  - len(paste_controller.MENU_ROWS)
                                  # **`- len(plugin_installer.MENU_GAPS)` as of
                                  # [#339](https://github.com/aseeber/PyFiji/issues/339)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — and
                                  # it is the **second** term here naming `ij.io.SaveDialog`,
                                  # after `- (len(writer.MENU_GAPS) - 1)` sixty lines up.
                                  # Those two terms are now the whole of that mechanism's
                                  # thirteen labels, and the pair is worth reading together:
                                  # `writer`'s eleven reach the chooser through
                                  # `FileSaver.getPath` on a row whose *argument* picks the
                                  # encoder, and this one reaches it as the fall-through of a
                                  # fork whose arms are picked by the **file name the user
                                  # chose out of a first dialog** — so a chooser peer would
                                  # move twelve of the thirteen rows to a second refusal and
                                  # this one to a third dialog.
                                  #
                                  # **The module was already in the package**, carrying the
                                  # static `download` that `Cache Sample Images ` has used
                                  # since #48 — `contrast_adjuster`'s shape one term up, and
                                  # only the second time this arithmetic has gained a
                                  # `MENU_GAPS` term from a file the tree already had.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #318's reasons: no `MENU_ROWS`, so
                                  # no built class for an arm to be unbuilt against, and
                                  # `NeedsMechanism` is inside `command_survey.BACKLOG`.
                                  - len(plugin_installer.MENU_GAPS)
                                  # **`- len(fractal_box_counter.MENU_ROWS)` as of
                                  # [#428](https://github.com/aseeber/PyFiji/issues/428)**,
                                  # one row off `NotBuilt` and onto `runs` — and the **first
                                  # term here whose class raises `NotTranscribed` from inside
                                  # a row that runs**. Every other `MENU_ROWS` subtraction
                                  # above either refuses nothing or splits, with the refusing
                                  # labels named in a `MENU_GAPS` term beside it;
                                  # `FractalBoxCounter.plot` stops at `ij.gui.Plot` four
                                  # methods below the click and no label declares it.
                                  #
                                  # That is honest here and would not be in general, which is
                                  # the reason worth keeping: `command-effects.tsv:367` is
                                  # `THREW` on both measured specimens and **neither reaches
                                  # the refusal** — pass a stops at `isBinary` after the roi
                                  # is already gone, pass b at the runner's type check. A
                                  # `MENU_GAPS` entry would have refused at the door and made
                                  # both cells unreachable, so the term is `MENU_ROWS` and
                                  # `UNBUILT_ARMS` is untouched: one label, no
                                  # `BUILT_LABELS`, `IJ_Props.txt:359` registers a bare class
                                  # name, so there is no argument to have an unbuilt arm of.
                                  - len(fractal_box_counter.MENU_ROWS)
                                  # **`- len(fft_filter.MENU_ROWS)` as of
                                  # [#414](https://github.com/aseeber/PyFiji/issues/414)**,
                                  # one row off `NotBuilt` and onto `runs`, from a module
                                  # that has been in the tree since #352 **backing no row at
                                  # all**. `ij1/fft_filter.py` held one public method with no
                                  # `MENU_ROWS` and no `MENU_GAPS`, which
                                  # `executer._register_module` reads as registering nothing,
                                  # so the row classified `NotBuilt` against a class PyFiji
                                  # already had a third of. That is the arrangement this term
                                  # closes, and it is the only one of its shape here.
                                  #
                                  # It refuses from inside a row that runs, as the term above
                                  # does, and for the pixel type rather than for a method:
                                  # `filter:65` and `:137` are `ColorProcessor.getBrightness`
                                  # and `setBrightness`, which `ij1/color_processor.py` does
                                  # not have. `command-effects.tsv:320` is `OK` on both
                                  # measured specimens — 8-bit and 16-bit — so neither cell
                                  # reaches the refusal and a `MENU_GAPS` entry would have
                                  # refused at the door and made both unreachable.
                                  # `UNBUILT_ARMS` is untouched: one label,
                                  # `IJ_Props.txt:316` registers a bare class name, so there
                                  # is no argument to have an unbuilt arm of.
                                  - len(fft_filter.MENU_ROWS)
                                  # **`- len(grouped_z_projector.MENU_ROWS)` as of
                                  # [#368](https://github.com/aseeber/PyFiji/issues/368)**,
                                  # one row off `NotBuilt` and onto `runs` — and the module
                                  # that carries it refuses **nothing**. Every one of
                                  # `GroupedZProjector`'s four methods is transcribed, both
                                  # arms of `run`'s hyperstack test included, which is the
                                  # first term on this list whose module holds no
                                  # `NotTranscribed` at all. The two absences the row can
                                  # still reach are `ZProjector`'s, named in
                                  # `z_projector.do_hyper_stack_projection` where ij1 makes
                                  # the calls; a refusal written in the new module would have
                                  # claimed an absence of this class's own.
                                  # `UNBUILT_ARMS` is untouched: one label, and
                                  # `IJ_Props.txt:173` registers a bare class name.
                                  - len(grouped_z_projector.MENU_ROWS)
                                  # **`- len(montage_maker.MENU_ROWS)` as of
                                  # [#374](https://github.com/aseeber/PyFiji/issues/374)**,
                                  # one row off `NotBuilt` and onto `runs`, and the module
                                  # that carries it holds **two** `NotTranscribed`s — which
                                  # is the entry above's shape inverted and the pair is worth
                                  # reading together. `GroupedZProjector` refused nothing
                                  # because its four methods are four methods; `MontageMaker`
                                  # refuses `drawLabel` (`:267-280`, which is
                                  # `getStringWidth` and `drawString` and no arithmetic this
                                  # side can keep) and `run`'s composite arm (`:37-59`, which
                                  # reads `ImagePlus.getImage` once per channel). Neither is
                                  # on the path of a shipped default: `label` is unticked at
                                  # `:15` and forced false under a macro at `:91`, and the
                                  # composite arm needs a `CompositeImage` in front.
                                  # `UNBUILT_ARMS` is untouched: one label, and
                                  # `IJ_Props.txt:155` registers a bare class name, so there
                                  # is no argument to have an unbuilt arm of.
                                  - len(montage_maker.MENU_ROWS)
                                  # **`- len(z_axis_profiler.MENU_GAPS)` as of
                                  # [#409](https://github.com/aseeber/PyFiji/issues/409)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — and
                                  # the first term on this list whose module was written to
                                  # transcribe the class **and then declared no `MENU_ROWS`
                                  # at all**. `ZAxisProfiler` is transcribed end to end;
                                  # `getZAxisProfile:252` is `analyzer.saveResults(stats,
                                  # roi)`, which reaches `ResultsTable.setDefaultHeadings` on
                                  # slice 1 of every profile, so a `MENU_ROWS` here would
                                  # have had `command_survey.classify_row` answer **runs**
                                  # for a row that raises before it returns. That is the one
                                  # answer this port must never give, and it is why the term
                                  # is `MENU_GAPS` where `montage_maker`'s above is
                                  # `MENU_ROWS`.
                                  #
                                  # **`- len(z_axis_profiler.MENU_ROWS)` as of
                                  # [#587](https://github.com/aseeber/PyFiji/issues/587)**,
                                  # which made the row run: the module now declares
                                  # `MENU_ROWS` and no `MENU_GAPS` at all, so this term is
                                  # the same `1` arrived at from the other side. Worth the
                                  # edit rather than a `getattr` with a default, because
                                  # the paragraph above is the record of **why** it was
                                  # `MENU_GAPS` and that reason has been discharged rather
                                  # than worked around: `classify_row` answers *runs* now
                                  # and the row does run.
                                  - len(z_axis_profiler.MENU_ROWS)
                                  # **`- len(slicer.MENU_ROWS)` as of
                                  # [#386](https://github.com/aseeber/PyFiji/issues/386)**,
                                  # one row off `NotBuilt` and onto `runs` — and the **largest
                                  # class any term on this list has moved**, at 764 lines.
                                  # `ij.plugin.Slicer` is transcribed end to end and holds one
                                  # `NotTranscribed`, in `draw_line`, behind ij1's own
                                  # `getCanvas()==null` guard and under a `!IJ.isMacro()` the
                                  # measured click never takes. So this is `montage_maker`'s
                                  # shape with the exposure argument inverted: that row's two
                                  # raises need a ticked checkbox and a composite in front,
                                  # and this one's needs a **window** — which the interactive
                                  # arm cannot reach anyway, because
                                  # `generic_dialog.layout` refuses this dialog's two-column
                                  # message first. `UNBUILT_ARMS` is untouched:
                                  # `IJ_Props.txt`'s `stacks10` registers a bare class name,
                                  # so there is no argument to have an unbuilt arm of.
                                  - len(slicer.MENU_ROWS)
                                  # **`- len(projector.MENU_ROWS)` as of
                                  # [#376](https://github.com/aseeber/PyFiji/issues/376)**,
                                  # one row off `NotBuilt` and onto `runs`, and the **first
                                  # term on this list whose class throws out of a menu row on
                                  # a real input**. `ij.plugin.Projector` is transcribed end
                                  # to end and holds two `NotTranscribed`s, both behind two
                                  # conditions at once — `zScale:787`'s three-argument
                                  # `IJ.run` needs *Interpolate* over a 16- or 32-bit source,
                                  # and `:220`'s `toHyperStack` needs a hyperstack with more
                                  # than one channel. Neither is on the plain click, on any
                                  # of the three axes, or on any of the three methods, so
                                  # the entry above's shape without its dialog problem: this
                                  # row's interactive arm has **no** two-column message and
                                  # `generic_dialog.layout` does not refuse it.
                                  # `UNBUILT_ARMS` is untouched: `IJ_Props.txt`'s `stacks13`
                                  # registers a bare class name, so there is no argument to
                                  # have an unbuilt arm of.
                                  - len(projector.MENU_ROWS)
                                  # **`- len(threshold_adjuster.MENU_GAPS)` as of
                                  # [#452](https://github.com/aseeber/PyFiji/issues/452)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — and it
                                  # is `- len(contrast_adjuster.MENU_GAPS)`'s shape two hundred
                                  # lines up at a third of the size, on the same superclass and
                                  # for the same reason: `ij.plugin.frame.ThresholdAdjuster`
                                  # extends `PlugInDialog`, so `super("Threshold")` has built
                                  # the `java.awt.Dialog` before the constructor's first test.
                                  #
                                  # The difference from that term is the one this row's module
                                  # is about: `ContrastAdjuster` overrides `run(String)` and
                                  # this class overrides **no** `PlugIn` entry at all, so
                                  # `:873`'s `public void run()` — which is `Runnable`'s worker
                                  # body — is the only method of that name in 1,037 lines.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #451's reasons one term up: no
                                  # `MENU_ROWS`, so no built class for an arm to be unbuilt
                                  # against, and `NeedsMechanism` is inside
                                  # `command_survey.BACKLOG`.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#555](https://github.com/aseeber/PyFiji/issues/555)**,
                                  # which built the window: the row **runs**. The fifth swap
                                  # of this shape, and the first where the module declares
                                  # **no** `BUILT_LABELS` — one label, so `executer`'s
                                  # contract does not ask for the second table and the
                                  # complement is empty by construction rather than by
                                  # inspection. `UNBUILT_ARMS` is untouched for the reason
                                  # the #452 entry above gives from the other side:
                                  # `IJ_Props.txt:124` is a bare class name, so there is no
                                  # argument to have an unbuilt arm of.
                                  - len(threshold_adjuster.MENU_ROWS)
                                  # **`- len(calibration_bar.MENU_GAPS)` as of
                                  # [#354](https://github.com/aseeber/PyFiji/issues/354)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **ninth** `MENU_GAPS` term here, and the first whose class
                                  # is refused by a *widget* rather than by a window, a
                                  # ResultsTable or a plot. `- len(profiler.MENU_GAPS)` is the
                                  # nearest shape and this is its other half: `Plots...` and
                                  # `Calibration Bar...` stop at the same `addCheckboxGroup`
                                  # in two different classes, so the mechanism that has the
                                  # most rows in the queue now has two of its four terms in
                                  # this expression.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #452's reasons one term up: no
                                  # `MENU_ROWS`, so no built class for an arm to be unbuilt
                                  # against, and `NeedsMechanism` is inside
                                  # `command_survey.BACKLOG`. It does not move `TICKETS`
                                  # either, for the same reason and worth saying because a
                                  # ticket **was** discharged: `NeedsMechanism` is in the
                                  # backlog, so the queue keeps emitting this row under a
                                  # different bucket and the ticket unit cannot see the
                                  # difference. What moved is the count of rows still
                                  # somebody's to *build*, which no pin here holds —
                                  # `.claude/ralph/destination_check.py` is the oracle for
                                  # that and it reads 57 → 56.
                                  - len(calibration_bar.MENU_GAPS)
                                  # **`- len(stack_combiner.MENU_ROWS)` as of
                                  # [#387](https://github.com/aseeber/PyFiji/issues/387)**,
                                  # one row off `NotBuilt` and onto `runs`, and the **first
                                  # of the recent terms whose finding is a guard that is
                                  # simply absent**. `StackCombiner.java:14` promises the
                                  # background in every unused area and `:86`/`:121` guard
                                  # the fill on the dimension perpendicular to the join, so
                                  # a pair that differs only in **depth** keeps
                                  # `createProcessor`'s zeros. Nothing here is refused:
                                  # 844 reference cells over 68 calls agree and the class's
                                  # five methods are all transcribed.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: `IJ_Props.txt`'s
                                  # `tools_01` registers a bare class name, so there is no
                                  # argument to have an unbuilt arm of. It **does** move
                                  # `BACKLOG_ROWS` and, unlike the three `MENU_GAPS` terms
                                  # above it, `TICKETS` as well — a row that runs leaves the
                                  # backlog where a row that names a mechanism stays in it.
                                  - len(stack_combiner.MENU_ROWS)
                                  # **`- len(stack_reducer.MENU_ROWS)` as of
                                  # [#390](https://github.com/aseeber/PyFiji/issues/390)**,
                                  # one row off `NotBuilt` and onto `runs`, and the **second
                                  # term here whose finding is a guard that is absent rather
                                  # than wrong** — `- len(stack_combiner.MENU_ROWS)` six
                                  # lines up is the first. `StackReducer` reduces along two
                                  # axes and rescales exactly one: `:100`'s
                                  # `cal.pixelDepth *= zfactor` is the only calibration
                                  # statement in the class, so a reduction in T moves
                                  # nothing, and `Calibration.scaled()` cannot see
                                  # `frameInterval` at all. Nothing here is refused: 572
                                  # reference cells over 44 calls agree and the class's four
                                  # methods are all transcribed.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: `IJ_Props.txt`'s
                                  # `tools_09` registers a bare class name, so there is no
                                  # argument to have an unbuilt arm of. It **does** move
                                  # `BACKLOG_ROWS` and `TICKETS`, #387's shape exactly, and
                                  # not `BACKLOG_GROUPS` — `Image ▸ Stacks ▸ Tools ` keeps
                                  # one row behind `ij.plugin.StackPlotter`.
                                  - len(stack_reducer.MENU_ROWS)
                                  # **`- len(avi_writer.MENU_GAPS)` as of
                                  # [#410](https://github.com/aseeber/PyFiji/issues/410)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **tenth** `MENU_GAPS` term here, and the first whose
                                  # class is transcribed byte for byte and still refuses.
                                  # `- len(z_axis_profiler.MENU_GAPS)` is the nearest shape
                                  # and this is its opposite: that class stops *inside* the
                                  # method a click calls, so a `MENU_ROWS` entry would have
                                  # claimed a row that raises before it returns. This one
                                  # stops one statement into `run` at `ij.io.SaveDialog` and
                                  # everything under the chooser — `writeImage`, 300 lines of
                                  # RIFF — agrees with ij1 on every byte of 11 files.
                                  #
                                  # So the term is the arithmetic's clearest case of the
                                  # distinction the buckets are for: the *row* moved one step
                                  # and the *class* moved all the way, and no pin here can
                                  # tell those apart. It joins the eleven
                                  # `ij.plugin.filter.Writer` rows already waiting on that
                                  # chooser, which makes `File ▸ Save As` twelve rows behind
                                  # one mechanism and the largest such group in the queue.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #452's and #354's reasons: no
                                  # `MENU_ROWS`, so no built class for an arm to be unbuilt
                                  # against, and `NeedsMechanism` is inside
                                  # `command_survey.BACKLOG`. `destination_check.py` reads
                                  # 55 → 54 still somebody's to build.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#482](https://github.com/aseeber/PyFiji/issues/482)**,
                                  # which built the chooser and found the row still short:
                                  # `writeImage:337-351` renders a showing overlay through
                                  # `setPositionWithoutUpdate`, and the reference's specimen
                                  # has one. So the row is `an unbuilt arm` rather than a
                                  # mechanism gap, the term is the same 1, and the attribute
                                  # it is read off is the only thing that moved. It **does**
                                  # move `- UNBUILT_ARMS`, which the entry below records.
                                  - len(avi_writer.MENU_ROWS)
                                  # **`- len(line_graph_analyzer.MENU_ROWS)` as of
                                  # [#429](https://github.com/aseeber/PyFiji/issues/429)**,
                                  # one row off `NotBuilt` and onto `runs` — and it is the
                                  # first term here for a row whose *whole observable* is a
                                  # window PyFiji has not got and which is still built. The
                                  # tracer under `Analyze Line Graph` is 120 lines of curve
                                  # following and none of it needs
                                  # `ij.gui.Plot.setLimitsToFit`; only `:179` does (and
                                  # `:164`'s constructor did until
                                  # [#570](https://github.com/aseeber/PyFiji/issues/570)
                                  # built it). So the click runs, 315
                                  # reference cells grade what it computed, and the refusal
                                  # is raised from inside `analyze` rather than from the
                                  # registry — `ij1/fractal_box_counter.py:190-193`'s ruling,
                                  # applied for the second time.
                                  #
                                  # It does not move `- UNBUILT_ARMS`: `IJ_Props.txt:360`
                                  # registers a bare class name, so there is no argument to
                                  # have an unbuilt arm of. It **does** move `BACKLOG_ROWS`
                                  # 185 → 184 and `TICKETS` 61 → 60, for
                                  # `stack_combiner.MENU_ROWS`' reason one term above.
                                  - len(line_graph_analyzer.MENU_ROWS)
                                  # **`- len(xy_coordinates.MENU_GAPS)` as of
                                  # [#408](https://github.com/aseeber/PyFiji/issues/408)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **eleventh** `MENU_GAPS` term here, and the first whose
                                  # class reaches `ij.io.SaveDialog` **twice**. The row has
                                  # two doors: an area selection goes to
                                  # `saveSelectionCoordinates:144` and everything else to
                                  # `run:86`, and both are the same chooser, so one sentence
                                  # covers a fork rather than a statement.
                                  #
                                  # `- len(avi_writer.MENU_GAPS)` is the nearest shape and
                                  # this differs from it in one way worth the line: that
                                  # class's chooser is the **whole** of what its row waits
                                  # on, and this one's is not. `addMessage:59` passes a
                                  # seven-line string, which `GenericDialog.java:794-795`
                                  # builds an `ij.gui.MultiLineLabel` for, and
                                  # `ij1/generic_dialog.py:1879-1886` refuses that at layout
                                  # — so on the full-image door a click stops one statement
                                  # *earlier* than the chooser. The mechanism named is still
                                  # the chooser, because it is the gap neither door avoids
                                  # and because `command_survey.MECHANISM_NAMES` must match
                                  # exactly one entry per live refusal.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #410's reasons unchanged: no
                                  # `MENU_ROWS`, so no built class for an arm to be unbuilt
                                  # against, and `NeedsMechanism` is inside
                                  # `command_survey.BACKLOG`. `destination_check.py` reads
                                  # 53 → 52 still somebody's to build, and `File ▸ Save As`
                                  # keeps its twelve while the chooser's whole queue reaches
                                  # **fifteen labels across four submenus** — `File ▸ Save`
                                  # and `Plugins ▸ Install...` were already on it, and this
                                  # is the first from `Analyze`.
                                  #
                                  # **The term flipped to `MENU_ROWS` with
                                  # [#516](https://github.com/aseeber/PyFiji/issues/516)**,
                                  # and it is the **first** term of this expression to change
                                  # which table it reads without changing what it subtracts.
                                  # `MENU_GAPS` emptied and `MENU_ROWS` gained the one label,
                                  # so the sum is identical and the destination is not: the
                                  # row went from `NeedsMechanism` to `runs`. That is the
                                  # property this expression is pinned for, stated for the
                                  # first time by a term rather than by a comment —
                                  # `new_plugin`'s pair above *split* across the two names and
                                  # this one *moved* between them, which are the only two ways
                                  # a class can cross and the second had never happened.
                                  #
                                  # The paragraph above is now history and one clause of it was
                                  # wrong rather than stale: *"the mechanism named is still the
                                  # chooser, because it is the gap neither door avoids"* was
                                  # overturned by #507 (the chooser landed with #482 and the
                                  # label was a click's wall), and the name it was re-filed
                                  # under -- `ResultsTable.saveAs` -- was overturned by #516,
                                  # which measured the file against the four-byte SHA-256
                                  # prefix the cell is actually written in and found it Fiji's
                                  # own on both specimens.
                                  - len(xy_coordinates.MENU_ROWS)
                                  # **`- len(xy_writer.MENU_GAPS)` as of
                                  # [#450](https://github.com/aseeber/PyFiji/issues/450)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **twelfth** `MENU_GAPS` term here and the third in a row
                                  # naming `ij.io.SaveDialog`. The term above it is the one
                                  # to read it against: that row's chooser is not the whole
                                  # of what it waits on, and this one's **is** — sixty-five
                                  # lines, one fork, no `GenericDialog` anywhere in the
                                  # class. So the three consecutive terms are the same
                                  # mechanism at three different depths: `AVI_Writer`'s with
                                  # 631 transcribed lines behind it, `XYCoordinates`' with a
                                  # second absence in front of it on one of two doors, and
                                  # this one with nothing on either side of the statement.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #410's and #408's reasons
                                  # unchanged. `destination_check.py` reads 51 → 50 still
                                  # somebody's to build, `File ▸ Save As` goes from twelve
                                  # rows on this chooser to **thirteen**, and the chooser's
                                  # whole queue reaches **sixteen labels across four
                                  # submenus** — two of them now labelled `XY Coordinates`,
                                  # one with a trailing space in `File ▸ Import` that is
                                  # **built** and is not on this list at all.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#482](https://github.com/aseeber/PyFiji/issues/482)**,
                                  # which built the chooser this row's sentence named and
                                  # found the sentence right: the row **runs**. It leaves
                                  # `NotBuilt` by the same one row it left it by before, so
                                  # the term is unchanged and only the attribute moved.
                                  - len(xy_writer.MENU_ROWS)
                                  # **`- len(roi_writer.MENU_GAPS)` as of
                                  # [#430](https://github.com/aseeber/PyFiji/issues/430)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **thirteenth** `MENU_GAPS` term here, the fourth in a row
                                  # naming `ij.io.SaveDialog`, and the props line directly
                                  # *above* the term before it: `save14` against `save15`.
                                  #
                                  # The four consecutive terms are now the same mechanism at
                                  # four depths, and this one is the shallowest by a distance
                                  # the others cannot show: the 479-line class under its
                                  # chooser was transcribed at #123 and graded byte for byte
                                  # then, so what this landing built below `:42` is a door
                                  # and four statements. A term here costs the same whether
                                  # the row brought its own writer or found one already in
                                  # the tree, which is worth one sentence in the place the
                                  # cost is counted.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #410's, #408's and #450's reasons
                                  # unchanged. `destination_check.py` reads 50 → 49 still
                                  # somebody's to build, `File ▸ Save As` goes from thirteen
                                  # rows on this chooser to **fourteen**, and the chooser's
                                  # whole queue reaches **seventeen labels across four
                                  # submenus**.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#482](https://github.com/aseeber/PyFiji/issues/482)**,
                                  # which built the chooser this row's sentence named and
                                  # found the sentence right: the row **runs**. It leaves
                                  # `NotBuilt` by the same one row it left it by before, so
                                  # the term is unchanged and only the attribute moved.
                                  - len(roi_writer.MENU_ROWS)
                                  # **`- len(measurements_writer.MENU_GAPS)` as of
                                  # [#373](https://github.com/aseeber/PyFiji/issues/373)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **fourteenth** `MENU_GAPS` term here, the fifth in a row
                                  # naming `ij.io.SaveDialog`, and the props line directly
                                  # *below* the one before that: `save14`, `save15`, `save16`
                                  # in three landings.
                                  #
                                  # The fifth consecutive term is the first that had a second
                                  # mechanism to choose from and did not take it.
                                  # `MeasurementsWriter.save` asks for an `ij.text.TextWindow`
                                  # at `:18` and an `ij.text.TextPanel` at `:21` before it
                                  # asks for a chooser at `:39`, so this row could have been a
                                  # term under *a non-image top-level window* — which is what
                                  # `text_writer`, one props line further down at `save17`,
                                  # is. It is here because the window arms end at
                                  # `TextPanel.java:1022` and `:1041`, two more `SaveDialog`s:
                                  # the window picks which chooser and never whether.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #410's, #408's and #450's reasons
                                  # unchanged. `destination_check.py` reads 49 → 48 still
                                  # somebody's to build, `File ▸ Save As` goes from fourteen
                                  # rows on this chooser to **fifteen**, and the chooser's
                                  # whole queue reaches **eighteen labels across four
                                  # submenus**.
                                  #
                                  # **`MENU_GAPS` -> `MENU_ROWS` as of
                                  # [#482](https://github.com/aseeber/PyFiji/issues/482)**,
                                  # which built the chooser this row's sentence named and
                                  # found the sentence right: the row **runs**. It leaves
                                  # `NotBuilt` by the same one row it left it by before, so
                                  # the term is unchanged and only the attribute moved.
                                  - len(measurements_writer.MENU_ROWS)
                                  # **`- len(circular_roi_maker.MENU_GAPS)` as of
                                  # [#355](https://github.com/aseeber/PyFiji/issues/355)**,
                                  # one row off `NotBuilt` and onto `NeedsMechanism` — the
                                  # **fifteenth** `MENU_GAPS` term here, and the first since
                                  # #447 to name `GenericDialog.addSlider` rather than
                                  # `ij.io.SaveDialog`. It is the **third** label on
                                  # `SLIDER_ABSENT` by identity, so a `Scrollbar` peer now
                                  # moves three of these terms in one commit where #447's
                                  # comment above could only promise two.
                                  #
                                  # **And it is the first `MENU_GAPS` term in this sum whose
                                  # row, in ij1, has already changed the image by the time it
                                  # reaches the statement PyFiji cannot build.**
                                  # `CircularRoiMaker.showDialog:36` is an unguarded
                                  # `drawRoi()` one line above `:38`'s `addSlider`, so the
                                  # refusal here is a *smaller* effect than ij1's at the same
                                  # point rather than the same effect stopped earlier. Every
                                  # other term in this sum refuses before anything the user
                                  # could see, and `docs/wayfinder/circular-roi-maker-rows.md`
                                  # §1 is the argument that this is the right answer anyway.
                                  #
                                  # It does not move `- UNBUILT_ARMS`, `BACKLOG_ROWS` or
                                  # `BACKLOG_GROUPS`, for #410's, #408's and #450's reasons
                                  # unchanged — `NeedsMechanism` is in `command_survey.BACKLOG`
                                  # and the class stays in `_BY_CLASS`.
                                  # `destination_check.py` reads 48 → 47 still somebody's to
                                  # build, and `Process ▸ FFT` keeps the last ticket its
                                  # submenu key has.
                                  - len(circular_roi_maker.MENU_ROWS)
                                  # **`- len(composite_converter.MENU_ROWS)` as of
                                  # [#357](https://github.com/aseeber/PyFiji/issues/357)**,
                                  # one row off `NotBuilt` and one onto `runs` — and the
                                  # first term in this expression whose **module was already
                                  # here**. `ij1/composite_converter.py` landed with
                                  # [#90](https://github.com/aseeber/PyFiji/issues/90),
                                  # carrying `makeComposite` and the private behind it, and
                                  # its header opened with the words *"Not the row."* until
                                  # now. Every other `MENU_ROWS` term above arrived with a
                                  # new file; this one is a class added to a file, which is
                                  # why `port_barrier.MODULES` does not move for it.
                                  #
                                  # It **empties a ticket key and not a backlog group**:
                                  # `ij.plugin.CompositeConverter @ all tiers` had this one
                                  # row, so `TICKETS` and `TICKETS_BY_CLASS` fall together
                                  # while `Image ▸ Color` keeps rows of its own and
                                  # `BACKLOG_GROUPS` and `TICKETS_BY_SUBMENU` hold — the
                                  # mirror of #432's term above, which emptied a submenu key
                                  # and left the class one standing.
                                  #
                                  # `destination_check.py` reads 47 → 46 still somebody's to
                                  # build.
                                  - len(composite_converter.MENU_ROWS)
                                  # **`- len(grid.MENU_GAPS)` as of
                                  # [#367](https://github.com/aseeber/PyFiji/issues/367)**,
                                  # one row off `NotBuilt` and **none** onto `runs`, so
                                  # there is no matching addition below — the fifth
                                  # `MENU_GAPS` term here after #294's, #305's, #325's and
                                  # #302's.
                                  #
                                  # What separates it from those four is the *reason* the
                                  # class stops. Each of them refuses at a window, a widget
                                  # or a table PyFiji has not built; this one refuses at a
                                  # **selection class** — `ij.gui.ShapeRoi`, the first new
                                  # name `MECHANISM_NAMES` has taken from `ij.gui` since
                                  # `ImageRoi`, and the first whose absence ADR 0007 §6 did
                                  # not decide. The overlay is a list of `Roi` by that
                                  # section's ruling; a `ShapeRoi` is a `Roi` with a
                                  # `java.awt.Shape` in it, and `ij1/roi.py` carries its
                                  # `COMPOSITE` type as a number with nothing behind it.
                                  #
                                  # **And it is the first term in this expression that
                                  # moves no other pin in this file at all.** `BACKLOG_ROWS`,
                                  # `BACKLOG_GROUPS`, `TICKETS`, `TICKETS_BY_CLASS` and
                                  # `TICKETS_BY_SUBMENU` every one of them hold, because
                                  # `NeedsMechanism` is a **backlog bucket**: the row
                                  # changed promise without leaving, so the ticket key
                                  # `ij.plugin.Grid @ all tiers` is still raised and the
                                  # group `Analyze ▸ Tools @ specimen-dependent` still has
                                  # it alongside `LineGraphAnalyzer`, `XYCoordinates`,
                                  # `ScaleBar` and `CalibrationBar`.
                                  #
                                  # What did move is `.claude/ralph/destination_check.py`,
                                  # whose `DISCHARGED_IN_PLACE` counts `NeedsMechanism` as
                                  # answered — so this landing is the cleanest instance in
                                  # the tree of the thing #367's own body warns about:
                                  # *do not read the backlog count as the oracle.* Two
                                  # counts here move by one and every other count in this
                                  # file by none.
                                  #
                                  # **`- len(grid.MENU_ROWS)` as of
                                  # [#548](https://github.com/aseeber/PyFiji/issues/548)**,
                                  # which built `ij.gui.ShapeRoi` and made the row run. The
                                  # `len()` is **the same number** — a module declares its
                                  # label in `MENU_GAPS` or in `MENU_ROWS` and never both —
                                  # so this subtraction is untouched and the matching
                                  # `+ len(grid.MENU_ROWS)` appears in the `runs` sum below.
                                  # The paragraph above said five pins hold and that is now
                                  # out of date in one direction only: `BACKLOG_ROWS` and
                                  # `TICKETS` fall by one each, because the row **leaves**
                                  # the backlog rather than changing promise inside it.
                                  - len(grid.MENU_ROWS)
                                  # **`- len(stack_plotter.MENU_GAPS)` as of
                                  # [#389](https://github.com/aseeber/PyFiji/issues/389)**,
                                  # one row off `NotBuilt` and **none** onto `runs` — the
                                  # sixth `MENU_GAPS` term here, and the second in a row to
                                  # move no other pin in this file. #367's entry above said
                                  # that shape out loud for the first time and this one is
                                  # its repeat, which is what turns it from an observation
                                  # into the rule: a `NeedsMechanism` landing moves two
                                  # counts here and every other count by none.
                                  #
                                  # What separates it from #367's is that the mechanism is
                                  # **not new**. `ij.gui.ProfilePlot` has been a
                                  # `MECHANISM_NAMES` entry since #290 and `gel_analyzer`
                                  # and `profiler` name it already, so this row costs the
                                  # vocabulary nothing at all — where #367 had to add
                                  # `ij.gui.ShapeRoi`. A row can therefore be discharged by
                                  # a mechanism entirely on credit, and this is the first
                                  # `MENU_GAPS` term in this expression that is.
                                  #
                                  # `destination_check.py` reads 45 → 44 still somebody's
                                  # to build.
                                  #
                                  # **`- len(stack_plotter.MENU_ROWS)` as of
                                  # [#579](https://github.com/aseeber/PyFiji/issues/579)**,
                                  # and the `len()` is **the same number** for `grid`'s
                                  # reason — a module declares its label in `MENU_GAPS` or
                                  # in `MENU_ROWS` and never both — so this subtraction is
                                  # untouched and the matching `+ len(stack_plotter.
                                  # MENU_ROWS)` appears in the `runs` sum below.
                                  #
                                  # The paragraph above has it backwards in one place now
                                  # and that is the entry: it reasoned that this row cost
                                  # the vocabulary nothing *because the mechanism was not
                                  # new*, and **this landing costs the vocabulary nothing
                                  # for the opposite reason** — `ij.gui.Plot` stays, with
                                  # `Plot Z-axis Profile` still behind it. A `MENU_GAPS`
                                  # term can arrive on credit and leave without a refund,
                                  # and neither direction tells you anything about how much
                                  # of the class was built: what paid this row is
                                  # `Plot.getSize`, five lines of `Plot.java`.
                                  - len(stack_plotter.MENU_ROWS)
                                  # **`- len(stack_labeler.MENU_GAPS)` as of
                                  # [#445](https://github.com/aseeber/PyFiji/issues/445)**,
                                  # one row off `NotBuilt` and **none** onto `runs` — the
                                  # seventh `MENU_GAPS` term here, and the third in a row to
                                  # move no other pin in this file. Two entries running had
                                  # already turned that into the rule; a third is what makes
                                  # it unremarkable, which is the point of writing the first
                                  # two down.
                                  #
                                  # It is #389's shape and not #367's — the mechanism is
                                  # **not new**. `java.awt.Graphics2D's own rasterisation`
                                  # has been a `MECHANISM_NAMES` entry since #335, where
                                  # `lut_viewer` named it for `Image ▸ Color ▸ Show LUT`, so
                                  # this row costs the vocabulary nothing and is the second
                                  # term here discharged entirely on credit.
                                  #
                                  # **What is new is that arriving on credit still moved
                                  # something**: #335's name had exactly one label and one
                                  # site, and `mechanism_reach.NARROW` held it for that
                                  # reason. A second label reaching it through two
                                  # `ImageProcessor` methods is what took it back out — so a
                                  # term that costs the vocabulary nothing can still cost a
                                  # *narrowness*, which neither entry above had to say.
                                  #
                                  # `destination_check.py` reads 44 → 43 still somebody's
                                  # to build.
                                  #
                                  # **It became `- len(stack_labeler.MENU_ROWS)` at
                                  # [#571](https://github.com/aseeber/PyFiji/issues/571)**
                                  # — one row off `NotBuilt` either way, so the
                                  # arithmetic did not move and only the spelling did.
                                  # `surface_plotter` four terms down is the precedent
                                  # and the reading is its, repeated because a second
                                  # instance is what makes it a rule: a row leaving
                                  # `NotBuilt` for `NeedsMechanism` and the same row
                                  # later leaving `NeedsMechanism` for `runs` are two
                                  # different events and **neither is visible here**.
                                  #
                                  # The paragraph above has to be corrected on one
                                  # point and it is the ticket's own finding. It reads
                                  # *a term that costs the vocabulary nothing can still
                                  # cost a narrowness* -- true -- and the thing it
                                  # could not see is that the mechanism this row
                                  # arrived on **was already built**:
                                  # `ImageProcessor.getStringWidth` landed at #378, one
                                  # day after #445. So the second label that took
                                  # #335's name out of `mechanism_reach.NARROW` was
                                  # waiting on nothing, and this term sat in the
                                  # subtracted column for a hundred and ninety tickets
                                  # on a sentence that was false when it was written.
                                  - len(stack_labeler.MENU_ROWS)
                                  # **`- len(histogram.MENU_GAPS)` as of
                                  # [#369](https://github.com/aseeber/PyFiji/issues/369)**,
                                  # one row off `NotBuilt` and **none** onto `runs` — the
                                  # eighth `MENU_GAPS` term here, and the fourth in a row to
                                  # move no other pin in this file.
                                  #
                                  # It is #445's shape and not #367's: the mechanism is not
                                  # new. `ij.gui.HistogramWindow` has been a
                                  # `MECHANISM_NAMES` entry since #301, where `distribution`
                                  # named it for `Analyze ▸ Distribution...`. **What is new
                                  # is that the entry named this row in advance** — its
                                  # comment reads *"`Analyze > Histogram` (#369) is the
                                  # second row on the same name and is not #301's to
                                  # build"* — so this is the first term in this chain
                                  # discharged against a queue position written down by
                                  # number before the row was taken.
                                  #
                                  # And `mechanism_reach.NARROW` does **not** move, which
                                  # separates it from #445 one entry up: that name's site
                                  # set is the `HistogramWindow` constructor, and a second
                                  # label reaching the same constructor widens nothing.
                                  #
                                  # `destination_check.py` reads 44 → 43 still somebody's
                                  # to build.
                                  #
                                  # **`MENU_GAPS` became `MENU_ROWS` at
                                  # [#569](https://github.com/aseeber/PyFiji/issues/569)**,
                                  # which built the class the entry named in advance. The
                                  # term stays in the subtracted column and changes which
                                  # dict it reads, exactly as `stack_labeler`'s did one
                                  # entry up — and the two are now the **pair** that says
                                  # what this column measures: a term here is *one row of
                                  # this menu that `NotBuilt` does not get to claim*, and
                                  # whether the row refuses or runs is a different question
                                  # the partition answers elsewhere.
                                  - len(histogram.MENU_ROWS)
                                  # **`- len(scale_bar.MENU_ROWS)` as of
                                  # [#378](https://github.com/aseeber/PyFiji/issues/378)**,
                                  # one row off `NotBuilt` and onto `runs`, and the **first
                                  # term on this list whose class is answered by a shipped
                                  # asset rather than by arithmetic**. `ij.plugin.ScaleBar`
                                  # is transcribed end to end and holds one
                                  # `NotTranscribed`, on `drawOverlayOnProcessor` — which is
                                  # `montage_maker`'s `drawLabel` wall one class over, and
                                  # the fourth module to name it. The exposure argument is
                                  # the same shape as the two entries above and turns on a
                                  # **default** rather than on a guard: `useOverlay` is true
                                  # at `:785`, so the shipped click adds `Roi`s and reaches
                                  # no rasterizer, while a macro forces it false at `:233`
                                  # and does. What is new is the other direction — the row's
                                  # own arithmetic needed `ImageProcessor.getStringWidth`,
                                  # whose second term is a rasterized glyph box, so
                                  # `src/pyfiji/ij1/glyph_ink.txt` had to be measured before
                                  # a single coordinate could be computed.
                                  # `UNBUILT_ARMS` is untouched: `IJ_Props.txt`'s `tools06`
                                  # registers a bare class name, so there is no argument to
                                  # have an unbuilt arm of.
                                  #
                                  # `destination_check.py` reads 43 → 42 still somebody's
                                  # to build.
                                  - len(scale_bar.MENU_ROWS)
                                  # **`- len(surface_plotter.MENU_ROWS)`, and it was
                                  # `MENU_GAPS` from
                                  # [#407](https://github.com/aseeber/PyFiji/issues/407)
                                  # until [#563](https://github.com/aseeber/PyFiji/issues/563)**
                                  # — one row off `NotBuilt` either way, which is why this
                                  # term's *arithmetic* did not move when the row started
                                  # running and only its spelling did.
                                  #
                                  # That is the useful thing about this list: a row leaving
                                  # `NotBuilt` for `NeedsMechanism` and the same row later
                                  # leaving `NeedsMechanism` for `runs` are two different
                                  # events, and **neither is visible here**. The second one
                                  # is visible in `BACKLOG_ROWS`, in `TICKETS`, in the
                                  # mechanism queue and in `silent_arms.ROW_EXPOSURE`, all
                                  # of which moved on the same commit.
                                  #
                                  # #407's own note is kept because it is the reason the
                                  # row could sit here for so long: `command-effects.tsv:358`
                                  # drove this row with every checkbox clear, which is the
                                  # arm where `Draw_Axis` is off and no `drawString` is
                                  # reached — so the row refused a *click* while
                                  # reproducing its own committed cell byte for byte on
                                  # both ADR 0014 specimens, and `recorded-defaults.md` had
                                  # already filed it under `diverges`. #563's landing is
                                  # what made the clicked arm answerable, against a
                                  # reference `surface_plotter_survey.GATED` had been
                                  # holding since #407.
                                  #
                                  # `destination_check.py` reads 42 → 41 still somebody's
                                  # to build.
                                  - len(surface_plotter.MENU_ROWS)
                                  # **`- len(lut_editor.MENU_ROWS)` as of
                                  # [#371](https://github.com/aseeber/PyFiji/issues/371)**,
                                  # one row, and it is the term directly above read the
                                  # other way up. That one is `MENU_GAPS` — the row left
                                  # `NotBuilt` for `NeedsMechanism` and stayed in the
                                  # backlog; this one is `MENU_ROWS` and the row leaves
                                  # both. Two consecutive one-row tickets on this list,
                                  # adjacent terms, opposite declarations, and the same
                                  # subtraction of one here: whichever bucket a row lands
                                  # in, it is not `NotBuilt` any more, which is the only
                                  # thing this expression is about.
                                  #
                                  # `Image ▸ Color ▸ Edit LUT...` runs because the click
                                  # `command-effects.tsv:175` recorded is the macro arm,
                                  # where `GenericDialog.showDialog` disposes the dialog
                                  # unpainted (`:1509-1512`) and `applyLUT` runs — so the
                                  # 192x192 swatch grid PyFiji cannot draw is on an arm
                                  # the reference never took. `destination_check.py` reads
                                  # 41 → 40 still somebody's to build.
                                  - len(lut_editor.MENU_ROWS)
                                  # **`- len(orthogonal_views.MENU_GAPS)` as of
                                  # [#375](https://github.com/aseeber/PyFiji/issues/375)**,
                                  # one row off `NotBuilt` and none onto `runs` — the tenth
                                  # `MENU_GAPS` term here, and the first whose mechanism
                                  # had only **one** label before it. `a listener registry`
                                  # was written for `Plugins ▸ Utilities ▸ Monitor Events`
                                  # and has held a single row since; this makes it two, so
                                  # the term costs the vocabulary nothing and the *queue* a
                                  # name that had never been shared.
                                  #
                                  # `run:110` is `addListeners(canvas)` and
                                  # `addListeners:168-177` is eight statements subscribing
                                  # one object to seven registries. The row's javadoc opens
                                  # *"projects **dynamically**"*, so the subscriptions are
                                  # the feature rather than plumbing around it — and the
                                  # sentence says in as many words that paying them is not
                                  # enough, because `setOverlay:777` is
                                  # `new ShapeRoi(path)` three times per redraw.
                                  #
                                  # `destination_check.py` reads 40 → 39 still somebody's
                                  # to build.
                                  - len(orthogonal_views.MENU_GAPS)
                                  - len(executer.NO_FAITHFUL_FORM))
    assert counted["NotIj1"] == 0, "no install, so no third-party class in the table"
    # The eleventh bucket, and its sibling arm is the assertion that matters: `Refresh Menus`
    # is the **same class** at `arg="menus"`, so a ruling that had been written per class
    # rather than per row would show up here as 2.
    #
    # **[#315](https://github.com/aseeber/PyFiji/issues/315) took that sibling and this number
    # did not move**, which is the sharper form of the same claim. This comment used to end
    # *"and stays `NotBuilt`"*; the row is now `NeedsMechanism`, on a mechanism `Update
    # ImageJ...` cannot reach and could not be filed under. One class, two rows, two refusal
    # vocabularies — and the branch that separates them is `arg.equals("menus")` at
    # `ImageJ_Updater.java:17`, one statement above everything ADR 0018 §7 speaks about.
    #
    # **[#529](https://github.com/aseeber/PyFiji/issues/529) made that sibling *run* and this
    # number still did not move**, which is the strongest form the claim can take: the two
    # rows of one class are now as far apart as this partition can put them, one ruled never
    # and one running, and a class-level ruling would have to be both at once.
    assert counted["NoFaithfulForm"] == len(executer.NO_FAITHFUL_FORM) == 1
    # The other side of that subtraction, asserted rather than inferred from the sum: a
    # mutation that registered the row and left it refusing would keep the total right.
    # **`- UNBUILT_ARMS` as of #141, and it is the first term here that takes rows *off*
    # `runs` without building or breaking anything.** Eleven rows read as running and raise
    # `NotTranscribed` when clicked, because `command_survey.is_built` asked the **class** and
    # two classes dispatch on the argument. Nothing moved; the count was wrong, in the one
    # direction ADR 0018 §5 cares about — a row claiming to work.
    #
    # Not folded into `RUNNING_ROWS`, for the reason every term above is spelled out: 51 is
    # what the bare tree ran before any of this, each `+` is a ticket that built something, and
    # a correction is neither. It is its own term so that the day an arm is built it comes off
    # this subtraction and goes onto the additions, which is where a reader can see it.
    # **[#545](https://github.com/aseeber/PyFiji/issues/545) adds three**, and they are the
    # first terms on this side whose `len()` is read off a dict that was `MENU_GAPS` on the
    # commit before. Every `+` here is a ticket that transcribed something and this one did
    # too — `GenericDialog.add_slider` — but the three modules it moved transcribed nothing
    # new between them: `Rotator`, `Translator` and `CircularRoiMaker` were built whole
    # under their refusals, and what arrived was a 50x17 peer measurement three files away.
    #
    # **Their `NotBuilt` terms stay subtractions and that is the point.** A `NeedsMechanism`
    # row and a running row are both "not `NotBuilt`", so the other side of this partition
    # cannot see the landing at all; only this side moves. The first draft of #545 flipped
    # the signs over there instead and the running total came out six short — two per row,
    # which is what a term costs when it is moved rather than added.
    assert counted["runs"] == (RUNNING_ROWS + 10 + len(filters3d.MENU_ROWS)
                               + len(rotator.MENU_ROWS)
                               + len(translator.MENU_ROWS)
                               + len(circular_roi_maker.MENU_ROWS)
                               + len(simple_commands.BUILT_LABELS)
                               # **`+ len(xy_coordinates.MENU_ROWS)` as of
                               # [#516](https://github.com/aseeber/PyFiji/issues/516)**, one
                               # row, and it is the first term added to this side by a ticket
                               # that **built nothing for it**. Every `+` above is a ticket
                               # that transcribed something; this row's two writers have been
                               # here since #408 and its chooser since #482, and what moved
                               # was the reading: #507 re-filed the refusal onto
                               # `ResultsTable.saveAs` on an eleven-byte gap, and #516
                               # compared the file against the four-byte SHA-256 prefix the
                               # cell is written in -- `command_effects.js:669`, `:695-705`,
                               # where the test had used a `zlib.crc32` -- and found the bytes
                               # Fiji's own on both specimens.
                               #
                               # So the comment four paragraphs down is now literally true of
                               # a plus term rather than only of `- UNBUILT_ARMS`: *nothing
                               # moved; the count was wrong*. It was wrong in the **other**
                               # direction this time -- a row claiming not to work -- which
                               # ADR 0018 §5 does not cover and which no instrument in this
                               # tree looks for.
                               #
                               # `MENU_ROWS` and not `BUILT_LABELS` because the module
                               # declares one label, which is `executer.ROW_DECLARATIONS`'
                               # rule: the second table is owed only by a module with more
                               # than one row to split.
                               + len(xy_coordinates.MENU_ROWS)
                               + THRESHOLDER_ROWS
                               + len(browser_launcher.BUILT_LABELS)
                               # **`MENU_ROWS` and not `BUILT_LABELS`, unlike the four terms
                               # above it**, and the asymmetry is `- UNBUILT_ARMS`' doing
                               # rather than a slip: that term corrects for rows whose class
                               # `is_built` credits and whose own arm raises, so a class
                               # arriving with unbuilt arms has to be credited in full here
                               # or the correction subtracts them twice. `converter` and
                               # `animator` reached the same arithmetic by predating the
                               # correction; #224's class is the first to arrive after it.
                               + len(options.MENU_ROWS)
                               # **`MENU_ROWS` again, and here the two spellings are equal**:
                               # `zoom.BUILT_LABELS` names all eight, so the term is the same
                               # number either way. `MENU_ROWS` is written because the term
                               # above it is, and because the equality is the finding — a
                               # class every one of whose arguments has a branch is the first
                               # to arrive here since the correction was added, and it adds
                               # nothing to `UNBUILT_ARMS`.
                               + len(zoom.MENU_ROWS)
                               # **`BUILT_LABELS` again, and here the two spellings are equal
                               # while the class still refuses four rows** — because those
                               # four are `MENU_GAPS` and never enter `MENU_ROWS` at all.
                               # `simple_commands` has the same shape and #290 is the second
                               # class to arrive with it, which is what makes the equality a
                               # property of *where the split is drawn* rather than a
                               # coincidence: a class that refuses at the row leaves
                               # `MENU_ROWS` clean, and one that refuses at the argument
                               # (`converter`, `animator`, `options`) does not.
                               + len(gel_analyzer.BUILT_LABELS)
                               # **`BUILT_LABELS` a third time, equal a third time, and this
                               # class is the one that shows what the equality is *not*.**
                               # `clipboard` refuses at the row like the two above it, so
                               # `MENU_ROWS` is clean and the spellings agree — but two of its
                               # five built rows refuse on an *arm* (`System Clipboard` for a
                               # text clipboard, `Internal Clipboard` for a round selection)
                               # and neither joins `UNBUILT_ARMS`. So the equality says where
                               # the *registration* split is drawn and says nothing about
                               # whether a click always completes; `UNBUILT_ARMS` counts
                               # arguments with no branch, not arms that raise.
                               + len(clipboard.BUILT_LABELS)
                               # **`BUILT_LABELS` a fourth time and the equality holds a
                               # fourth time**, less the pair #145 already credited — see
                               # `IMAGE_MATH_BEFORE_307`. What this class adds to the pattern
                               # is scale rather than shape: fourteen rows onto `runs` in one
                               # ticket, where the previous largest was `SIMPLE_COMMANDS`'
                               # four. A class that refuses at the row leaves `MENU_ROWS`
                               # clean however many rows it has, and `UNBUILT_ARMS` is
                               # untouched again.
                               + IMAGE_MATH_RUNS_307
                               # **`BUILT_LABELS` a fifth time and the equality holds a fifth
                               # time**, plus the popup row that shares one of the five
                               # labels. What this class adds is the *ratio*: five of its
                               # thirteen labels run and eight refuse, where every class
                               # above it ran the majority of its rows. A class that refuses
                               # at the row leaves `MENU_ROWS` clean however lopsided the
                               # split, so `UNBUILT_ARMS` is untouched a fifth time — and
                               # `Add Selection...` is in `BUILT_LABELS` while carrying two
                               # `NotTranscribed` raises inside it, which is `clipboard`'s
                               # point made again and the reason the equality is about
                               # registration and not about clicks.
                               + len(overlay_commands.BUILT_LABELS)
                               + len(OVERLAY_COMMANDS_POPUP_ROWS)
                               # **`BUILT_LABELS` a sixth time, equal a sixth time, and the
                               # ratio is `overlay_commands`' inverted**: nine of ten labels
                               # run and one refuses, where that class ran five of thirteen.
                               # Same rule underneath both — a class that refuses at the *row*
                               # leaves `MENU_ROWS` clean whichever way the split falls — and
                               # `UNBUILT_ARMS` is untouched a sixth time. `Variance...` and
                               # `Top Hat...` are in `BUILT_LABELS` while each carries a
                               # `NotTranscribed` reachable on a 16- or 32-bit image, which is
                               # `Add Selection...`'s point a third time.
                               + len(rank_filters.BUILT_LABELS)
                               # ~~#327's two, and no popup addend on this side: the row the
                               # ROI popup draws twice is one of the two that *refuse*.~~
                               # **#508's three, and the popup addend moves to this side with
                               # the label it belongs to.** `Measure` runs, so the row the ROI
                               # popup draws is no longer one of the refusing two and the
                               # tuple `ANALYZER_POPUP_ROWS` names has to be added here
                               # instead of below — which is the first time a term on this
                               # side has gained a popup addend by a *landing* rather than by
                               # a class arriving. The tuple is spelled rather than `1` for
                               # its own reason, and it is the reason the move is visible: a
                               # `+ 1` here would have left the two sides summing correctly
                               # with nothing saying which row had changed sides.
                               + len(analyzer.BUILT_LABELS) + len(ANALYZER_POPUP_ROWS)
                               # **#306's three, and the first term on this side that is
                               # neither a `BUILT_LABELS` nor a `MENU_ROWS`.** `hotkeys`
                               # declares `MENU_ANY_ARGUMENT`, so its built rows are whatever
                               # the command table hands it that `MENU_GAPS` has not claimed —
                               # which is a subtraction rather than a table, and the reason
                               # `HOTKEYS_ROWS` is a pin. `browser_launcher` reached this side
                               # with a `BUILT_LABELS` beside its `MENU_ANY_ARGUMENT`; this
                               # class has none, because there is no label to list: two of the
                               # three rows exist only on the team's install and the third is
                               # `*Z Project...`.
                               #
                               # **And all three of them RUN while two of them refuse**, which
                               # no term here has done before. `Hotkeys.run`'s `else` is
                               # `new Executer(arg); e.run()`, so `*Tile` and `*PNG...` are
                               # transcribed rows that reach the rulings of `Window > Tile` and
                               # `File > Save As > PNG...` — counted in *those* rows' buckets,
                               # not twice here. `Add Selection...`'s point a fourth time, and
                               # the sharpest: here the raise is not even in this class.
                               + (HOTKEYS_ROWS - len(hotkeys.MENU_GAPS))
                               # #324's three, and `UNBUILT_ARMS` is untouched again — the
                               # `per_module` dict asserted below does not gain an `fft` key,
                               # because neither of this class's two refusals is an arm: both
                               # are `MENU_GAPS` entries, so both read `NeedsMechanism`.
                               # One of the three carries a `NotTranscribed` a click can
                               # reach — `Inverse FFT`, down either of its two special-case
                               # branches — which is `Add Selection...`'s point a fifth time.
                               # `Redisplay Power Spectrum` is the counter-case and the more
                               # interesting one: its unbuilt half is *provably* unreachable,
                               # because `setProperty("FHT", ..)` has one writer in the whole
                               # of ij1 and it is inside this class's own refusal, so the
                               # module names that absence in prose and puts no raise there.
                               + len(fft.BUILT_LABELS)
                               # **`BUILT_LABELS` an eighth time and the equality holds an
                               # eighth — and here it holds because the class has no split
                               # at all.** #326's four rows all run: `window_organizer
                               # .BUILT_LABELS` is the whole of its `MENU_ROWS`, it declares
                               # no `MENU_GAPS`, and `UNBUILT_ARMS` is untouched a ninth
                               # time. So the term is the same number in all three spellings,
                               # which `zoom` above it already was — the two of them are this
                               # arithmetic's only classes with nothing to split, and the
                               # equality is a property of a class whose every argument has a
                               # branch rather than of where a split was drawn.
                               + len(window_organizer.BUILT_LABELS)
                               # **`BUILT_LABELS` a ninth time and the equality holds a
                               # ninth**, for #326's reason exactly: #351's four rows all
                               # run, `edm.BUILT_LABELS` is the whole of its `MENU_ROWS`, it
                               # declares no `MENU_GAPS` and `UNBUILT_ARMS` is untouched a
                               # tenth time. Three classes with nothing to split now, and
                               # the third one settles what the pair could not say: the
                               # equality is not a property of window arrangement being
                               # easy. `EDM` reaches `MaximumFinder`'s watershed half,
                               # writes an 8SSEDT distance transform and sets a threshold,
                               # and still splits nowhere — because nothing it needs is a
                               # host.
                               + len(edm.BUILT_LABELS)
                               # **`BUILT_LABELS` a tenth time and the equality holds a
                               # tenth**, trivially: #353's class has one row, it runs,
                               # `binner.BUILT_LABELS` is the whole of its `MENU_ROWS`, it
                               # declares no `MENU_GAPS` and `UNBUILT_ARMS` is untouched an
                               # eleventh time. A one-row class cannot split, so this term
                               # says nothing about where a split gets drawn — it is here
                               # because the three spellings have to keep agreeing, and the
                               # day somebody adds a second `Transform` row to this module
                               # is the day it starts saying something.
                               + len(binner.BUILT_LABELS)
                               # **`+ len(command_finder.MENU_ROWS)` as of
                               # [#321](https://github.com/aseeber/PyFiji/issues/321)**, and
                               # it is the one row of that ticket's eight that runs — the
                               # other seven are inside `UTILITIES_ROWS_321` above with no
                               # addition here. **`MENU_ROWS` and no `BUILT_LABELS`**, which
                               # `executer.ROW_DECLARATIONS` requires only of a module with
                               # more than one label: this module has exactly one and a click
                               # runs it, so the third spelling would be a copy of the first.
                               #
                               # The interesting part of this term is that nothing was built
                               # for it: `ij1/command_finder.py` has been a transcription
                               # since #15 and `ui/command_finder.py` its window, so what
                               # #321 added was a `MENU_ROWS`, a static and a seam. A row can
                               # sit in `NotBuilt` — *"ij1 answers this row with
                               # ij.plugin.CommandFinder"* — while the class it names is
                               # transcribed and its window is on screen, which is what
                               # `executer.MECHANISM_GAPS`' docstring calls the sentence that
                               # is *"true and useless"*.
                               + len(command_finder.MENU_ROWS)
                               # **`+ len(frame_commands.MENU_ROWS)` as of
                               # [#535](https://github.com/aseeber/PyFiji/issues/535)**, the
                               # **second** of #321's eight to run — and the one the paragraph
                               # above was the control for. `command_finder`'s term needed
                               # nothing built; this one needed a `PlugInFrame` subclass body,
                               # a list and a button, so the two together are the submenu's
                               # cheapest row and its first real one. `UTILITIES_ROWS_321`
                               # above is unmoved at eight across both, which is that
                               # constant's own prediction paying out for the first time.
                               + len(frame_commands.MENU_ROWS)
                               # **`+ len(event_listener.MENU_ROWS)` as of
                               # [#538](https://github.com/aseeber/PyFiji/issues/538)**, the
                               # **third** of #321's eight to run, so the submenu term above
                               # reads five gap tables and three row tables where it read six
                               # and two, and `UTILITIES_ROWS_321` does not move. That is the
                               # arrangement those eight `len()`s were written for, exercised
                               # on **two consecutive commits**: a term made of `len()`s pays
                               # when a label crosses *inside* it, and nothing in this file
                               # had to be re-counted to let either of them.
                               #
                               # The two terms beside it are what price this one. The eight
                               # rows of this submenu have now crossed at three very
                               # different costs: `command_finder` crossed with **nothing
                               # built** (a class transcribed since #15 and a window already
                               # on screen, so #321 added a `MENU_ROWS` and a seam), #535's
                               # `frame_commands` crossed with a `PlugInFrame` subclass body,
                               # and this one crossed with four registries and eleven firing
                               # sites across five files — **none of them in
                               # `ij1/event_listener.py`**, which is the part no other term
                               # in this sum can say. Three rows of one submenu, adjacent
                               # here, and every one of them is a `1`.
                               + len(event_listener.MENU_ROWS)
                               # **`+ len(grid.MENU_ROWS)` as of
                               # [#548](https://github.com/aseeber/PyFiji/issues/548)**, and
                               # the term it balances **did not change value**: line 6171 was
                               # `- len(grid.MENU_GAPS)` and is `- len(grid.MENU_ROWS)` now,
                               # one row either way, because a mechanism landing *swaps* a
                               # module's declaration rather than adding to it
                               # (`executer._register_module`'s invariant). That is #331's
                               # arrangement paying out a fourth time and the first on a
                               # module whose own gap table **disappears**, where #510's and
                               # #539's swapped a term inside a submenu constant.
                               #
                               # `Analyze ▸ Tools ▸ Grid...` is the sixth `MENU_GAPS` term in
                               # the subtraction above to become a `MENU_ROWS` one, and the
                               # only one so far whose mechanism retired on the same commit
                               # — so this `+1` and the `-1` in `MECHANISM_NAMES` are the
                               # same row counted in two tables.
                               + len(grid.MENU_ROWS)
                               # **`+ len(stack_plotter.MENU_ROWS)` as of
                               # [#579](https://github.com/aseeber/PyFiji/issues/579)**, the
                               # seventh `MENU_GAPS` term in the subtraction above to become
                               # a `MENU_ROWS` one — and the **first whose mechanism did not
                               # retire on the same commit**, which is what separates it
                               # from `grid`'s entry directly above.
                               #
                               # `ij.gui.Plot` keeps its `MECHANISM_NAMES` entry because
                               # `Plot Z-axis Profile` is still behind it, so this `+1` has
                               # no matching `-1` in that table and the vocabulary is flat
                               # at 23. #548's pair *"the same row counted in two tables"*
                               # is therefore the special case rather than the shape: a row
                               # leaves the queue when **its own** wall is built, and
                               # whether the name leaves with it is a fact about the other
                               # labels under it.
                               + len(stack_plotter.MENU_ROWS)
                               # tenth**, on the shortest tuple this arithmetic has: #358's
                               # one row runs, `contrast_enhancer.BUILT_LABELS` is the whole
                               # of its `MENU_ROWS`, it declares no `MENU_GAPS` and
                               # `UNBUILT_ARMS` is untouched an eleventh time. **A class with
                               # one row cannot split**, so this instance of the equality is
                               # the only one that carries no information about where a split
                               # would have been drawn — which is why the nine above it are
                               # the evidence and this one is the control.
                               + len(contrast_enhancer.BUILT_LABELS)
                               # **`BUILT_LABELS` and the two spellings are equal again**,
                               # for `zoom`'s reason and at nearly twice its size: every one
                               # of `ij.plugin.LutLoader`'s fourteen arguments has a branch,
                               # so the class adds nothing to `UNBUILT_ARMS`
                               # ([#372](https://github.com/aseeber/PyFiji/issues/372)). The
                               # thirteen palette rows share one `if`-ladder and the
                               # fourteenth shares its file reader — which is why a class
                               # with one unbuilt arm inside it (`openTextLut`) still has no
                               # unbuilt *label*: the arm is behind a file-length gate rather
                               # than behind an argument.
                               + len(lut_loader.BUILT_LABELS)
                               # **`BUILT_LABELS` again and equal again**, on the **smallest
                               # multi-row class** in this arithmetic — two rows, nothing to
                               # split ([#377](https://github.com/aseeber/PyFiji/issues/377)).
                               # `binner` and `contrast_enhancer` are the two one-row terms
                               # above, and their comments say a one-row class cannot split;
                               # this one can and does not — both of `ij.plugin.Resizer`'s
                               # arguments have a branch (`crop` and the empty string), so
                               # `UNBUILT_ARMS` is untouched again. What the class *does*
                               # refuse it refuses on arms inside a built row —
                               # `zScale`, `ShapeRoi.and`, the bicubic gather — which is
                               # `Add Selection...`'s point once more.
                               + len(resizer.BUILT_LABELS)
                               # **`+ IMPORT_ROWS_331_RUN` as of
                               # [#331](https://github.com/aseeber/PyFiji/issues/331)**, three
                               # rows out of the seven its `NotBuilt` term takes — and the
                               # first addition here that is **not** a `len()` of one module's
                               # declaration, because the three rows are three files.
                               #
                               # `UNBUILT_ARMS` is untouched, and for a reason none of the
                               # terms above has: each of the three modules answers exactly one
                               # label and every one of them reads no argument at all
                               # (`IJ_Props.txt` gives all three a bare class name). A class
                               # with no argument cannot have an unbuilt *arm* in the sense
                               # that correction is about. What the three do refuse they refuse
                               # inside a built row — `xy_reader.run`'s two, and
                               # `list_virtual_stack`'s stack half — which is
                               # `Add Selection...`'s point a fourth time.
                               + IMPORT_ROWS_331_RUN
                               # **`+ len(stack_editor.BUILT_LABELS)` as of
                               # [#388](https://github.com/aseeber/PyFiji/issues/388)**, two
                               # rows, and `BUILT_LABELS` equals `MENU_ROWS` again — for the
                               # reason `resizer`'s comment gives and one this arithmetic has
                               # not had: the class's third label never enters `MENU_ROWS` at
                               # all. So this is `gel_analyzer`'s and `clipboard`'s shape (a
                               # class that refuses **at the row**, leaving `MENU_ROWS` clean)
                               # arriving on a class whose refusing row is not a refusal of
                               # the class at all — `convertStackToImages` is one of three
                               # arms and the other two run.
                               #
                               # `UNBUILT_ARMS` is untouched. Both registered arguments have a
                               # branch, and the arms this class does refuse it refuses inside
                               # `convertStackToImages`, which no `MENU_ROWS` label reaches.
                               + len(stack_editor.BUILT_LABELS)
                               # **`+ IMAGE_COLOR_ROWS_335_RUN` as of
                               # [#335](https://github.com/aseeber/PyFiji/issues/335)**, three
                               # rows out of the six its `NotBuilt` term takes — the second
                               # addition here that is not one module's `len()`, after
                               # `IMPORT_ROWS_331_RUN`, and for the same reason: three rows,
                               # three files.
                               #
                               # `UNBUILT_ARMS` is untouched, and for `IMPORT_ROWS_331_RUN`'s
                               # reason exactly — each of the three modules answers one label
                               # and `IJ_Props.txt` gives all three a bare class name, so
                               # there is no argument to have an unbuilt arm of. What the
                               # three refuse they refuse **inside a built row**, which is
                               # `Add Selection...`'s point a fifth time and is unusually
                               # visible here: every one of the three refuses on an arm a
                               # click on a *multichannel* image would take, and the reference
                               # has no such specimen, which is why all three cells are
                               # `THREW` at a guard.
                               + IMAGE_COLOR_ROWS_335_RUN
                               # **`+ len(hyper_stack_maker.BUILT_LABELS)` as of
                               # [#370](https://github.com/aseeber/PyFiji/issues/370)**, and
                               # it is the whole of that ticket's `NotBuilt` term: two rows,
                               # two labels, one class, both running.
                               #
                               # `UNBUILT_ARMS` is untouched, and the reason is worth stating
                               # because this class has an arm it refuses: both labels carry
                               # a **bare class name** in `IJ_Props.txt` (`:26`, `:185`), so
                               # there is no argument to have an unbuilt arm of, and the arm
                               # it does refuse — `label_hyperstack` — is selected by the
                               # dialog's `Label images` checkbox rather than by a label.
                               # `commands.BUILT_LABELS`' own comment is where that limit was
                               # written down first.
                               + len(hyper_stack_maker.BUILT_LABELS)
                               # **`+ SELECTION_ROWS_314_RUN` as of
                               # [#314](https://github.com/aseeber/PyFiji/issues/314)**, three
                               # rows out of the four its `NotBuilt` term takes — the third
                               # addition here that is not one module's `len()`, after
                               # `IMPORT_ROWS_331_RUN` and `IMAGE_COLOR_ROWS_335_RUN`, and
                               # for their reason: three rows, three files.
                               #
                               # `UNBUILT_ARMS` is untouched, and for those two terms' reason
                               # exactly — each of the three modules answers one label and
                               # `IJ_Props.txt:84,89,90` gives all three a bare class name,
                               # so there is no argument to have an unbuilt arm of. Two of
                               # the three refuse **inside a built row**: `Straighten...` on
                               # the line selection its cell is measured refusing, and
                               # `Specify...` on the live-dialog event PyFiji makes none of.
                               + SELECTION_ROWS_314_RUN
                               # **`+ len(stack_reverser.BUILT_LABELS)` as of
                               # [#391](https://github.com/aseeber/PyFiji/issues/391)**, two
                               # rows, and `BUILT_LABELS` equals `MENU_ROWS` for a reason
                               # neither `stack_editor`'s nor `hyper_stack_maker`'s term has:
                               # the class has **one arm**. `run` reads no argument and
                               # branches on the image alone, so there is no second arm for a
                               # label to be short of — which is why the tuple is written
                               # `tuple(MENU_ROWS)` here and would be a tautology if it were
                               # not also what `executer.is_built` requires above one label.
                               #
                               # `UNBUILT_ARMS` is untouched, for the reason
                               # `hyper_stack_maker`'s term gives: both props entries are bare
                               # class names (`IJ_Props.txt:181`, `:194`), so there is no
                               # argument to have an unbuilt arm of. What this class refuses
                               # it refuses **inside a built row** — `flipStack`'s composite
                               # branch, which `run`'s own hyperstack guard makes unreachable
                               # — and that is `Add Selection...`'s point once more.
                               + len(stack_reverser.BUILT_LABELS)
                               # **`+ ADJUST_ROWS_316_RUN` as of
                               # [#316](https://github.com/aseeber/PyFiji/issues/316)**,
                               # three rows out of the four its `NotBuilt` term takes — the
                               # fourth addition here that is not one module's `len()`, after
                               # `IMPORT_ROWS_331_RUN`, `IMAGE_COLOR_ROWS_335_RUN` and
                               # `SELECTION_ROWS_314_RUN`, and for their reason: three rows,
                               # three files.
                               #
                               # `UNBUILT_ARMS` is untouched, and for those three terms'
                               # reason exactly — each module answers one label and
                               # `IJ_Props.txt:125,127,129` gives all three a bare class
                               # name, so there is no argument to have an unbuilt arm of.
                               # **One of the three refuses inside a built row on an arm a
                               # click reaches every day**: `Color Threshold...` answers a
                               # non-RGB image and raises for an RGB one, where
                               # `stack_reverser`'s refused branch is unreachable and
                               # `Straighten...`'s needs a line selection. Same bucket, three
                               # different distances from a user.
                               + ADJUST_ROWS_316_RUN
                               # **`+ ANALYZE_ROWS_301_RUN` as of
                               # [#553](https://github.com/aseeber/PyFiji/issues/553)**, one
                               # row out of the four `ANALYZE_ROWS_301` takes — and the
                               # first addition here that arrives on a **submenu term that
                               # had none**. #301 refused 4 of 4 and the subtraction went in
                               # alone; a mechanism ticket twelve dozen tickets later turned
                               # one of the four green, which is #150's landing rule
                               # operating on a submenu ledger rather than on a row. The
                               # constant is a `len()` over `scale_dialog.MENU_ROWS` and the
                               # subtraction reads the same dict, so the pair cannot come
                               # apart.
                               #
                               # `UNBUILT_ARMS` is untouched: `Menus.java:218` hard-codes
                               # this row with no argument, so there is nothing for an arm
                               # to be short of. What the row refuses it refuses **inside a
                               # built row** and only on a gesture — ticking *Global* before
                               # OK, which reaches `scale_dialog.GLOBAL_CALIBRATION_ABSENT`.
                               # That is `Color Threshold...`'s shape two terms up, at the
                               # one remove that matters: this one needs a user to tick a
                               # box, where that one needs an RGB image.
                               + ANALYZE_ROWS_301_RUN
                               # **`+ BATCH_ROWS_340_RUN` as of
                               # [#561](https://github.com/aseeber/PyFiji/issues/561)**, two
                               # rows out of the four `BATCH_ROWS_340` takes — the **second**
                               # addition to arrive on a submenu term that had none, three
                               # tickets after the first. #340 refused 4 of 4 and the
                               # subtraction went in alone; `ij.io.DirectoryChooser` landing
                               # turned two of the four green and re-filed the other two onto
                               # `GenericDialog.addTextAreas`, so this term and
                               # `ANALYZE_ROWS_301_RUN` together are what #150's landing rule
                               # looks like when a *mechanism* ticket pays a submenu ledger
                               # rather than a row ticket writing one.
                               #
                               # **It is the first of those two to arrive with more than one
                               # row**, and the pair came off one class each rather than off
                               # one class: `batch_measure` reaches the chooser in a single
                               # statement and `batch_converter` reaches it through a Button
                               # inside a dialog with three other walls in it. A mechanism
                               # that frees two rows at two depths is what #545's
                               # upper-bound rule predicts and what this term measures.
                               #
                               # `UNBUILT_ARMS` is untouched: `IJ_Props.txt`'s `batch01` and
                               # `batch02` are bare class names, so neither row has an
                               # argument to be short of. Both refuse **inside a built row**
                               # and only past the dialog — `MEASURE_ABSENT` on a folder with
                               # a readable image in it, `CONVERSION_ABSENT` on two real
                               # folders — which is `Color Threshold...`'s shape at a third
                               # remove: that one needs an image, `Set Scale...`'s needs a
                               # tick, and these two need a chooser answered.
                               + BATCH_ROWS_340_RUN
                               # **`+ HYPERSTACK_ROWS_317_RUN` as of
                               # [#317](https://github.com/aseeber/PyFiji/issues/317)**, one row
                               # out of the three its `NotBuilt` term takes.
                               #
                               # **`UNBUILT_ARMS` is untouched and here that needs an argument,
                               # because this is the first class to arrive with two arguments
                               # and only one of them built.** `HyperStackConverter` answers
                               # `hstostack` and refuses `stacktohs` — which is exactly the
                               # shape #141 measured eleven of — and it does *not* join that
                               # correction, because the refused argument is declared in
                               # `MENU_GAPS`. So `is_built` never credits it: the label
                               # classifies as `NeedsMechanism` rather than as `an unbuilt arm`,
                               # and a module that had put both labels in `MENU_ROWS` with one
                               # `BUILT_LABELS` entry would have moved `UNBUILT_ARMS` instead.
                               # The two tables are what make a two-argument class say which of
                               # the two it means, and `ij1/stack_editor.py` is the precedent.
                               + HYPERSTACK_ROWS_317_RUN
                               # **`+ len(substack_maker.BUILT_LABELS)` as of
                               # [#393](https://github.com/aseeber/PyFiji/issues/393)**, two
                               # rows, and `BUILT_LABELS` equals `MENU_ROWS` for
                               # `stack_reverser`'s reason: the class has **one arm**. `run`
                               # reads no argument and branches on the image alone, so there
                               # is no second arm for a label to be short of.
                               #
                               # `UNBUILT_ARMS` is untouched, because both props entries are
                               # bare class names and there is no argument to have an unbuilt
                               # arm of. What this class refuses it refuses **inside** a built
                               # row, twice over and at two distances: `run:37`'s hyperstack
                               # and composite dispatch, which any `IJ.create_hyper_stack`
                               # image walks into, and `ij.gui.MultiLineLabel`, which **every
                               # windowed click** on either row stops at — the same wall
                               # `Z Project...` and `Apply LUT` already stand behind with no
                               # gap declared. So this is the first term here whose rows run
                               # only under macro options, and `z_projector.MENU_ROWS` is the
                               # precedent that says the bucket is still `runs`.
                               + len(substack_maker.BUILT_LABELS)
                               # **`+ MACROS_ROWS_320_RUN` as of
                               # [#320](https://github.com/aseeber/PyFiji/issues/320)**, one
                               # row, spelled `MENU_ROWS` with **no** `BUILT_LABELS` beside
                               # it — `binner`'s and `contrast_enhancer`'s shape, because
                               # `executer.is_built` reads that declaration only from a
                               # module registering more than one label and this one
                               # registers one.
                               #
                               # `UNBUILT_ARMS` is untouched for `IMPORT_ROWS_331_RUN`'s
                               # reason: `IJ_Props.txt:385` gives the row a bare class name,
                               # so `run` is entered at the empty string and there is no
                               # second argument to be short of. What the class refuses it
                               # refuses **inside** the built row — `show_dialog:391-393`'s
                               # modal message box, on a file whose name ends in neither
                               # `.txt` nor `.ijm` — which is `Add Selection...`'s point
                               # again and the one `silent_arms.ROW_EXPOSURE` counts.
                               + MACROS_ROWS_320_RUN
                               # **`+ ANALYZE_TOOLS_ROWS_329_RUN` as of
                               # [#537](https://github.com/aseeber/PyFiji/issues/537)**, one
                               # row, spelled `MENU_ROWS` with **no** `BUILT_LABELS` beside
                               # it for `MACROS_ROWS_320_RUN`'s reason: the module registers
                               # one label and `executer.is_built` reads that declaration
                               # only from a module registering more than one.
                               #
                               # The term beside it, `ANALYZE_TOOLS_ROWS_329`, is the first
                               # submenu term in this file to gain a `_RUN` constant having
                               # had none — it refused 3 of 3 from #329 and refuses 2 of 3
                               # now. `UNBUILT_ARMS` is untouched: what the class refuses it
                               # refuses **inside** the built row, at twenty-nine of its
                               # window's thirty-one widgets, which is `Add Selection...`'s
                               # point again and the one `silent_arms.ROW_EXPOSURE` counts.
                               + ANALYZE_TOOLS_ROWS_329_RUN
                               # **`+ len(binary.BUILT_LABELS)` as of
                               # [#412](https://github.com/aseeber/PyFiji/issues/412)**, nine
                               # rows, and `BUILT_LABELS` equals `MENU_ROWS` because every
                               # one of the nine arguments is built — a nine-way dispatch
                               # with no unbuilt arm, where `converter`'s and `animator`'s
                               # nine and six each left most of theirs behind.
                               #
                               # Two of the nine run only under macro options, and they are
                               # the two that build a dialog: `Options...` and `Median`,
                               # whose prompt is `IJ.getNumber`'s in `setup` rather than
                               # `showDialog`'s. `z_projector.MENU_ROWS` is the precedent
                               # that says the bucket is still `runs`, and it is the arm both
                               # measured cells were taken on.
                               + len(binary.BUILT_LABELS)
                               # **`+ len(fft_math.MENU_ROWS) + len(fft_custom_filter
                               # .MENU_ROWS)` as of
                               # [#352](https://github.com/aseeber/PyFiji/issues/352)**, two
                               # rows in two one-row modules — `binner`'s and
                               # `contrast_enhancer`'s spelling, twice, because neither module
                               # registers more than one label and `executer.is_built` reads
                               # `BUILT_LABELS` only from one that does.
                               #
                               # **The third row this ticket built is not here and needs no
                               # term**: `+ len(fft.BUILT_LABELS)` above went three to four on
                               # its own when `FFT` moved out of `fft.MENU_GAPS`, and
                               # `FFT_ROWS` on the subtraction side is the sum of the two
                               # `len()`s and did not move. So a row crossing from
                               # `NeedsMechanism` to `runs` inside an already-counted class is
                               # invisible in this arithmetic by construction — which is what
                               # every `len()` spelling here is for, and the first time it has
                               # been load-bearing.
                               #
                               # `UNBUILT_ARMS` is untouched. Both new classes refuse
                               # **inside** their built rows — the RGB brightness pair, on an
                               # image shape — which is `Add Selection...`'s point again;
                               # `fft` gains two such raises on the same commit and still
                               # declares no new unbuilt argument.
                               + len(fft_math.MENU_ROWS)
                               + len(fft_custom_filter.MENU_ROWS)
                               # **`+ len(stack_maker.MENU_ROWS)` as of
                               # [#336](https://github.com/aseeber/PyFiji/issues/336)**, one
                               # row, and the *other* row of the same ticket has no term on
                               # this side at all — see the subtraction above. A one-row
                               # module with no second label, so `MENU_ROWS` and not
                               # `BUILT_LABELS`, which is `binner`'s and `contrast_enhancer`'s
                               # spelling.
                               #
                               # `UNBUILT_ARMS` is untouched: the class is transcribed whole
                               # and the one raise the ticket added is not in it —
                               # `ImagePlus.get_string_property`'s DICOM arm, a member of a
                               # third class that `StackMaker.info` calls, refusing inside a
                               # built row on a key shape this row cannot produce.
                               + len(stack_maker.MENU_ROWS)
                               # **`+ len(images_to_stack.MENU_ROWS)` as of
                               # [#337](https://github.com/aseeber/PyFiji/issues/337)**, one
                               # row, and unlike the term above it this ticket's *only* row
                               # is on this side — a submenu x tier ticket of one row that
                               # runs.
                               #
                               # `UNBUILT_ARMS` is untouched, and here for a reason no term
                               # above has had: the module raises `NotTranscribed` **nowhere
                               # at all**. `ij.plugin.ImagesToStack` is transcribed whole,
                               # its three untranscribed lines are the macro Recorder's
                               # guarded branch, and `tools/port_barrier.py`'s `MODULES`
                               # moves without either refusal pin following it.
                               + len(images_to_stack.MENU_ROWS)
                               # **`+ len(shadows.BUILT_LABELS)` as of
                               # [#433](https://github.com/aseeber/PyFiji/issues/433)**,
                               # nine rows, the biggest term on this side since the eight
                               # of `zoom`.
                               #
                               # `BUILT_LABELS` and not `MENU_ROWS`, and here the two
                               # spellings are equal — every one of the nine arguments has
                               # a branch, which is `zoom`'s shape and the third class to
                               # arrive with it. **`UNBUILT_ARMS` is untouched and the
                               # module raises `NotTranscribed` nowhere at all**, which is
                               # `images_to_stack`'s property one term above and is rarer
                               # than it looks for a class with nine rows: the one refusal
                               # a click can reach is `ij.setup_dialog`'s stack dialog,
                               # which belongs to `IJ` and is already on the queue.
                               + len(shadows.BUILT_LABELS)
                               # **`+ len(filters.BUILT_LABELS)` as of
                               # [#427](https://github.com/aseeber/PyFiji/issues/427)**,
                               # six rows, and the two spellings are equal again — the six
                               # `if (arg.equals(...))` blocks of `Filters.run` are all
                               # transcribed and there is no seventh.
                               #
                               # **`UNBUILT_ARMS` is untouched and this module raises
                               # `NotTranscribed` nowhere at all** either, which is the
                               # third class in a row with that property. What it *did* move
                               # is somebody else's refusal list: `byte_processor`'s
                               # `_UNREAD_ARMS` went from five arms to three, because
                               # `BLUR_MORE` and `FIND_EDGES` are these rows' and the three
                               # that stay belong to `Despeckle` and to the no-argument
                               # `erode()`/`dilate()` pair. A term here can shrink a
                               # refusal table without touching either pin below, and this
                               # is the first one that does.
                               + len(filters.BUILT_LABELS)
                               # **`+ len(filler.BUILT_LABELS)` as of
                               # [#426](https://github.com/aseeber/PyFiji/issues/426)**,
                               # five rows, and the two spellings are equal for the third
                               # landing running — but **not** because the class holds no
                               # refusal. `ij1/filler.py` raises `NotTranscribed` in five of
                               # its own methods, and `UNBUILT_ARMS` is still untouched,
                               # because not one of those raises is on the path a click
                               # takes: they are `TextRoi`'s glyphs, `drawLabel`'s string,
                               # and the polyline arm of `convertLineToArea`.
                               #
                               # `Analyze ▸ Label` is the sharpest of the five. Its click
                               # **is** a refusal — `IJ.isMacro()` is false outside
                               # `IJ.run`, so `Filler.label:124-127` errors and returns —
                               # and it is in `BUILT_LABELS` anyway, because reproducing ij1
                               # there means reproducing that. A row whose whole answer is
                               # ij1's own error message is built, not unbuilt, and this is
                               # the first term here that makes the distinction.
                               + len(filler.BUILT_LABELS)
                               # **`+ len(salt_and_pepper.MENU_ROWS)` as of
                               # [#432](https://github.com/aseeber/PyFiji/issues/432)**, and
                               # `MENU_ROWS` rather than `BUILT_LABELS` because the module
                               # declares no `BUILT_LABELS` at all: that tuple is what tells
                               # `command_survey.is_built` which *arms* of a multi-label
                               # module answer a click, and a module with one label has
                               # nothing to disambiguate. `images_to_stack`'s term above is
                               # the same spelling for the same reason.
                               + len(salt_and_pepper.MENU_ROWS)
                               # **`+ len(scaler.MENU_ROWS)` as of
                               # [#379](https://github.com/aseeber/PyFiji/issues/379)**, the
                               # same spelling a third time and for the same reason — one
                               # label, nothing to disambiguate, no `BUILT_LABELS`.
                               #
                               # What this term adds to the two above it is that its class
                               # *does* refuse a branch and still declares nothing here:
                               # `BICUBIC` raises inside `image_processor.scale`. That is
                               # `clipboard`'s distinction arriving on a single-label module
                               # — `UNBUILT_ARMS` counts arguments with no branch, not arms
                               # that raise — and it is why a reader looking for this row's
                               # one refusal will not find it in any term of this expression.
                               + len(scaler.MENU_ROWS)
                               # **`+ len(stack_statistics.MENU_ROWS)` as of
                               # [#392](https://github.com/aseeber/PyFiji/issues/392)**, the
                               # same spelling a fourth time and for the same reason — one
                               # label, nothing to disambiguate, no `BUILT_LABELS`.
                               #
                               # What this term adds to the three above it is that its module
                               # refuses **nothing**, not even a branch: `stack_statistics.py`
                               # holds no `raise` and `port_barrier.REFUSING_DEFS` does not
                               # move for it. It is the first row here whose transcription is
                               # complete on the first landing, and the reason is that the
                               # class it delegates to had already been built and measured.
                               + len(stack_statistics.MENU_ROWS)
                               # **`+ len(gaussian_blur_3d.MENU_ROWS)` as of
                               # [#366](https://github.com/aseeber/PyFiji/issues/366)**, the
                               # same spelling a fifth time and for the same reason -- one
                               # label, nothing to disambiguate, no `BUILT_LABELS`.
                               #
                               # What this term adds to the four above it is that its module
                               # refuses nothing **and neither do the two `ImageStack`
                               # methods it needed**: `image_stack.get_voxels` and
                               # `set_voxels` raise `IndexError` where ij1 raises and drop
                               # where ij1 drops, so `port_barrier.REFUSING_DEFS` does not
                               # move for this landing either. A raise that is ij1's own is
                               # not a refusal.
                               + len(gaussian_blur_3d.MENU_ROWS)
                               # **`+ len(background_subtracter.MENU_ROWS)` as of
                               # [#411](https://github.com/aseeber/PyFiji/issues/411)**, the
                               # same spelling a sixth time and for the same reason -- one
                               # label, nothing to disambiguate, no `BUILT_LABELS`.
                               #
                               # What this term adds to the five above it is that the module
                               # refuses nothing **and neither does the door outside ij1 it
                               # had to build**: `java_color.rgb_to_hsb` and `hsb_to_rgb`
                               # answer every one of the 6,856 colours the reference swept,
                               # so `port_barrier.REFUSING_DEFS` does not move for this
                               # landing either. Three consecutive rows now whose whole
                               # transcription is complete on the first landing.
                               + len(background_subtracter.MENU_ROWS)
                               # **`+ len(transformer.MENU_ROWS)` as of
                               # [#446](https://github.com/aseeber/PyFiji/issues/446)**, and
                               # the first term on this side worth **four**. It is also the
                               # first multi-label class since `filler` to arrive with every
                               # label built on the first landing, which is what keeps
                               # `UNBUILT_ARMS` at 6 while the term is 4.
                               #
                               # The module does refuse once -- `rotate_overlay`, for
                               # `ij.plugin.RoiRotator` -- so `port_barrier.REFUSING_DEFS`
                               # moves for this landing where it held still for the three
                               # above. The refusal is on an arm `setup:19-20` leaves
                               # unreachable whenever the image has no overlay, which is the
                               # same bargain `ij1/rotator.py` struck for the same missing
                               # class in the row directly beneath these four.
                               + len(transformer.MENU_ROWS)
                               # **`+ len(unsharp_mask.MENU_ROWS)` as of
                               # [#448](https://github.com/aseeber/PyFiji/issues/448)**, one
                               # row, and the first class to arrive on this side with **no
                               # `raise NotTranscribed` in it at all**. `port_barrier`'s
                               # `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` both hold while
                               # `MODULES` moves, which is the one combination the three
                               # pins had not yet shown.
                               #
                               # What it adds beside the row is a fix one submenu away: the
                               # runner's `CONVERT_TO_FLOAT` arm was taking a snapshot and
                               # passing `None` to the filter, which nothing had noticed
                               # because `convolver` is the only other class here that sets
                               # the flag and it refuses above the read.
                               + len(unsharp_mask.MENU_ROWS)
                               # **`+ len(paste_controller.MENU_ROWS)` as of
                               # [#330](https://github.com/aseeber/PyFiji/issues/330)**, one
                               # row, and the **second** addition here whose class is a
                               # `ij.plugin.frame.PlugInFrame` — `line_width_adjuster`'s term
                               # is the first, and #406 built the frame both stand on.
                               #
                               # What it adds beside the row is the reading in
                               # `tests/test_paste_controller.py` §6: nine rows of the team's
                               # menu are backed by an ij1 `PlugInFrame` subclass and the
                               # refusal census sees six, because a sentence only exists where
                               # a module wrote one. This row had none at all.
                               #
                               # `UNBUILT_ARMS` is untouched: one label, no `BUILT_LABELS`,
                               # and `Menus.java:146` registers a bare class name so there is
                               # no argument to have an unbuilt arm of.
                               + len(paste_controller.MENU_ROWS)
                               # **`+ len(fractal_box_counter.MENU_ROWS)` as of
                               # [#428](https://github.com/aseeber/PyFiji/issues/428)**, one
                               # row, and the first class to arrive on this side **carrying a
                               # `raise NotTranscribed` of its own**. #448's term directly
                               # above is the opposite corner — a class that arrived with
                               # none — and the pair is what says this side counts rows a
                               # click reaches rather than classes with nothing left to build.
                               #
                               # What it adds beside the row is `ij.measure.CurveFitter`'s
                               # `STRAIGHT_LINE` fit, whose `doFit` branch needs no
                               # `Minimizer` at all (`CurveFitter.java:214-218`) — so a file
                               # whose header had said for six tickets that *"the fitting is
                               # not here and is not owed"* gained a fitter for a row that is
                               # not `Analyze ▸ Calibrate...`.
                               + len(fractal_box_counter.MENU_ROWS)
                               # **`+ len(fft_filter.MENU_ROWS)` as of
                               # [#414](https://github.com/aseeber/PyFiji/issues/414)**, one
                               # row, and the first class to arrive on this side that had
                               # **already been in the tree for six landings**. #352 wrote
                               # `tileMirror` here for `Custom Filter...` and declared no row,
                               # so the file existed and the label stayed `NotBuilt`; what
                               # this term adds is the other six methods.
                               #
                               # What it adds beside the row is the first **float** evidence
                               # for `ij.process.FHT`, and the first for `inverseTransform` at
                               # all. That engine has had one measured cell since #352 —
                               # `Process ▸ FFT ▸ FFT`'s 16x16 8-bit power spectrum, a log
                               # scale over a 64x64 transform — and this ticket's `filter`
                               # group puts 208 whole round trips through it with nothing
                               # quantising the comparison.
                               + len(fft_filter.MENU_ROWS)
                               # **`+ len(grouped_z_projector.MENU_ROWS)` as of
                               # [#368](https://github.com/aseeber/PyFiji/issues/368)**, one
                               # row — and the first class to arrive on this side that
                               # **discharged another row's absence** rather than its own.
                               # `ZProjector.doHyperStackProjection` had been named in
                               # `ij1/z_projector.py` since #39 and `Z Project...` could not
                               # reach it; this class calls it directly on a plain stack by
                               # re-cutting the dimensions, so the row that pays for the arm
                               # is in `Image ▸ Stacks ▸ Tools ` and the row that gains it is
                               # in `Image ▸ Stacks` and was already counted here.
                               + len(grouped_z_projector.MENU_ROWS)
                               # **`+ len(montage_maker.MENU_ROWS)` as of
                               # [#374](https://github.com/aseeber/PyFiji/issues/374)**, one
                               # row — and the **second consecutive** class to arrive here
                               # having discharged another module's absence rather than its
                               # own. #368 built `ZProjector.doHyperStackProjection`; this one
                               # narrowed `ChannelSplitter.split`'s hyperstack arm, which had
                               # refused whole since #55 for a call ij1 makes only under
                               # `:88`'s `isComposite() && getMode()==GRAYSCALE`. Neither
                               # correction is visible in this sum, because in both cases the
                               # row that gains the arm was already on this side of it.
                               + len(montage_maker.MENU_ROWS)
                               # **`+ len(slicer.MENU_ROWS)` as of
                               # [#386](https://github.com/aseeber/PyFiji/issues/386)**, one
                               # row — and the **first of the recent four to arrive here having
                               # discharged nothing of anybody else's**. #368 built
                               # `ZProjector.doHyperStackProjection` and #374 narrowed
                               # `ChannelSplitter.split`; `ij.plugin.Slicer` needed neither,
                               # because what it wanted from `image_processor` did not exist
                               # to be narrowed — `get_interpolated_pixel`,
                               # `get_interpolated_rgb_pixel` and `get_interpolated_value` are
                               # three new functions rather than three repaired guards. So the
                               # two entries above say *a row can pay for an arm another row
                               # gains*, and this one says the other thing a landing can do:
                               # add a gather nothing had asked for, and gain the row itself.
                               + len(slicer.MENU_ROWS)
                               # **`+ len(projector.MENU_ROWS)` as of
                               # [#376](https://github.com/aseeber/PyFiji/issues/376)**, one
                               # row — and the **second** in a row to arrive here having
                               # discharged nothing of anybody else's. It needed `Duplicator`,
                               # `Concatenator`, `ChannelSplitter`, `RGBStackMerge`,
                               # `NewImage`, `CompositeImage` and `ImageProcessor.resize`, and
                               # every one of them was already built and already right: 1,852
                               # reference cells agree and not one of them came from narrowing
                               # a refusal. So the entry above says *a landing can add a
                               # gather nothing had asked for*, and this one says the quieter
                               # thing — a landing can be the first caller to put seven
                               # existing modules on one path and find nothing to repair.
                               + len(projector.MENU_ROWS)
                               # **`+ len(stack_combiner.MENU_ROWS)` as of
                               # [#387](https://github.com/aseeber/PyFiji/issues/387)**, one
                               # row — and the **third** in a row to arrive here having
                               # discharged nothing of anybody else's. It is the quieter
                               # entry above again with one difference: this class needed
                               # `ImageStack.addSlice`, `ImageProcessor.createProcessor`,
                               # `insert`, `color_value`, `fill` and
                               # `duplicator.create_image_plus`, every one of them built by a
                               # row in another submenu, and the only thing it had to add to
                               # the tree was `LUT.LutsDiffer` — a four-line predicate whose
                               # single caller in the whole 1.54p tree is `run:30`. So the
                               # three entries together read: a row can pay for an arm
                               # another row gains, a row can add a gather nobody asked for,
                               # and a row can arrive needing one predicate that exists for
                               # it alone.
                               + len(stack_combiner.MENU_ROWS)
                               # **`+ len(line_graph_analyzer.MENU_ROWS)` as of
                               # [#429](https://github.com/aseeber/PyFiji/issues/429)**, one
                               # row — and it is the **fourth** in a row to arrive having
                               # discharged nothing of anybody else's, and the first whose
                               # additions are two `ij.util` members rather than a method of
                               # a class this tree builds. `Tools.rank(double[])` and
                               # `ij.util.FloatArray` had no port at all; both are hosted at
                               # their one reader, the first as ten lines and the second as
                               # a Python `list`, which is `file_saver.py:117`'s rule and
                               # `folder_opener.rank`'s precedent for the same method's
                               # other overload. So the four entries together now read: a
                               # row can pay for an arm another row gains, a row can add a
                               # gather nobody asked for, a row can add a predicate exactly
                               # one row will ever call, and a row can add a utility that
                               # was never a class here to begin with.
                               + len(line_graph_analyzer.MENU_ROWS)
                               # **`+ len(stack_reducer.MENU_ROWS)` as of
                               # [#390](https://github.com/aseeber/PyFiji/issues/390)**, one
                               # row — and the **fifth** in a row to arrive having discharged
                               # nothing of anybody else's, which makes the run long enough
                               # to be the ordinary case rather than a streak. What it adds
                               # to the tree is not a class, a predicate or a utility but a
                               # **move**: `image_plus.java_int_cast` is
                               # `xy_coordinates.java_int_cast`'s body relocated to the
                               # module that already holds `java_round`, `java_round_to_int`
                               # and `java_double_string`, because `StackReducer.java:50`
                               # needed the same JLS §5.1.3 cast and importing it out of a
                               # row's module would have made `xy_coordinates` a utility
                               # provider. So the five entries now read: a row can pay for an
                               # arm another row gains, a row can add a gather nobody asked
                               # for, a row can add a predicate exactly one row will ever
                               # call, a row can add a utility that was never a class here,
                               # and a row can add **nothing at all** and instead give an
                               # existing function the home a second caller proves it needed.
                               + len(stack_reducer.MENU_ROWS)
                               # **`+ len(composite_converter.MENU_ROWS)` as of
                               # [#357](https://github.com/aseeber/PyFiji/issues/357)**, one
                               # row — and the **sixth** in a row to arrive having
                               # discharged nothing of anybody else's, except that this one
                               # did: `stack_converter.convert_to_rgb_hyperstack` stopped
                               # refusing on the same commit, because its whole refusal was a
                               # sentence naming this very ticket as the thing it stood
                               # behind. (Spelled that way round on purpose:
                               # `claim_audit`'s `waits on #N` census is a substring rule and
                               # a comment *about* a retired deferral must not read as one.)
                               # That is not a row and does not show
                               # here — it is an arm of a class whose rows already run — so
                               # the sixth entry reads differently from the five above
                               # without moving this number.
                               #
                               # What it adds to the tree is neither a class, a predicate, a
                               # utility nor a move but a **field**:
                               # `image_plus.ImagePlus.dimensions_set` is
                               # `ImagePlus.java:68`, one writer and one reader, and
                               # `composite_image.wrap` had called that reader an arm with no
                               # case. So the six entries now read: a row can pay for an arm
                               # another row gains, a row can add a gather nobody asked for,
                               # a row can add a predicate exactly one row will ever call, a
                               # row can add a utility that was never a class here, a row can
                               # give an existing function a home — and a row can make a
                               # branch somebody had ruled unreachable fire.
                               + len(composite_converter.MENU_ROWS)
                               # **[#482](https://github.com/aseeber/PyFiji/issues/482)'s
                               # four, and they are the first rows to reach this side from
                               # `NeedsMechanism` rather than from `NotBuilt`.** One
                               # mechanism was paid — `ij.io.SaveDialog`, eighteen labels —
                               # and four of the eighteen ran: `Tiff...`, `Selection...`,
                               # `XY Coordinates...` and `Results...`, one per module, each
                               # the whole of its own `MENU_ROWS` and its own
                               # `BUILT_LABELS`.
                               #
                               # A fifth left the queue and is **not** here:
                               # `avi_writer`'s `AVI... ` is in `MENU_ROWS` with an empty
                               # `BUILT_LABELS`, so it counts under `- UNBUILT_ARMS` below,
                               # which is why that pin went 6 -> 7 on the same commit. One
                               # ticket, one mechanism, and the two sides of this arithmetic
                               # moving in opposite directions for rows that were in the
                               # same bucket an hour earlier — which is what the
                               # `runs`/`an unbuilt arm` split is for.
                               + len(writer.BUILT_LABELS)
                               + len(roi_writer.BUILT_LABELS)
                               + len(xy_writer.BUILT_LABELS)
                               + len(measurements_writer.BUILT_LABELS)
                               # And `AVI... ` is added here **so that `- UNBUILT_ARMS` can
                               # take it away again**, which is the shape that pin's own note
                               # describes: a row is subtracted there only if it was counted
                               # as a registration here. Leaving it out of both would have
                               # been arithmetically identical and would have made the
                               # subtraction's population stop meaning *registered rows whose
                               # arm is unbuilt*.
                               + len(avi_writer.MENU_ROWS)
                               # **`+ len(command_lister.MENU_ROWS)` as of
                               # [#483](https://github.com/aseeber/PyFiji/issues/483)**, one
                               # row off `NeedsMechanism` and onto `runs` —
                               # `Plugins ▸ Shortcuts ▸ List Shortcuts`, on
                               # `ij.text.TextWindow`. The **second** mechanism paid in two
                               # landings, after #482's chooser, and the contrast between
                               # them is the reading: that one freed four rows of eighteen
                               # labels at once, this one frees **one of five** — because
                               # four of the five had already written into their own refusal
                               # that the window is not all they wait on
                               # (`tests/test_text_window.py` §6).
                               #
                               # No `BUILT_LABELS`, because the module's `MENU_ROWS` holds
                               # one label; and no movement in `- UNBUILT_ARMS`, because the
                               # row has no second arm to be unbuilt. The same module's
                               # `- len(command_lister.MENU_GAPS)` term above became
                               # `- len(command_lister.MENU_ROWS)` on the same commit and did
                               # **not** move, which is the first time a module has appeared
                               # on both sides of this file's two expressions at once.
                               + len(command_lister.MENU_ROWS)
                               # **`+ len(scale_bar.MENU_ROWS)` as of
                               # [#378](https://github.com/aseeber/PyFiji/issues/378)**, one
                               # row — and the **inverse** of the two entries above, which is
                               # what makes the three worth reading together. #386 added a
                               # gather nobody had asked for; #376 put seven existing modules
                               # on one path and found nothing to repair; this one could not
                               # compute a single coordinate until a **new measurement** was
                               # taken, because `ImageProcessor.getStringWidth` is
                               # `max(advance sum, rasterized ink box)` and only the first
                               # term had ever been measured. `src/pyfiji/ij1/glyph_ink.txt`
                               # is the second shipped font asset in this package and the
                               # first thing on this list that had to exist before the
                               # transcription could start rather than after it.
                               + len(scale_bar.MENU_ROWS)
                               # **`+ len(lut_editor.MENU_ROWS)` as of
                               # [#371](https://github.com/aseeber/PyFiji/issues/371)**, one
                               # row — and the **fourth** shape in the set the three entries
                               # above make, which is the one where nothing new had to be
                               # measured at all. #386 added a gather, #376 found seven
                               # modules already in place, #378 could not compute a
                               # coordinate until a font asset existed; this row needed
                               # `image_processor.set_color_model`, which has been here since
                               # #372, and `ij.measure.SplineFitter`, which is arithmetic
                               # with no measurement behind it. What it *did* need was a
                               # ruling: the arm `command-effects.tsv:175` recorded is the
                               # macro one, where the dialog is disposed unpainted, so the
                               # mechanism this row waits on is on an arm the reference never
                               # took.
                               #
                               # No `BUILT_LABELS`, because the module's `MENU_ROWS` holds one
                               # label; and no movement in `- UNBUILT_ARMS`, for
                               # `command_lister`'s reason two entries up — the row has no
                               # second arm to be unbuilt, it has a second *door*, and a door
                               # that raises is not an arm this expression counts.
                               + len(lut_editor.MENU_ROWS)
                               # **`+ len(new_plugin.BUILT_LABELS) +
                               # len(compiler.BUILT_LABELS)` as of
                               # [#495](https://github.com/aseeber/PyFiji/issues/495)**, seven
                               # rows off `NeedsMechanism` and onto `runs` -- the largest
                               # single move this expression has taken from the mechanism
                               # bucket, against #145's three.
                               #
                               # **Both classes appear on the subtraction side too**, and that
                               # is new: every earlier `BUILT_LABELS` term here belongs to a
                               # class whose subtraction is one constant, because the class
                               # either ran or refused as a whole. These two do neither --
                               # `new_plugin` is six running and three refusing, `compiler`
                               # one and one -- so each is *two* terms there and one here. A
                               # class split by the **install** rather than by the port is the
                               # shape that made it necessary; see the two entries beside
                               # `- len(new_plugin.MENU_GAPS)`.
                               #
                               # `UNBUILT_ARMS` is untouched: neither class gains an argument
                               # with no branch, and the seven absences
                               # `ij1/editor.NOT_TRANSCRIBED` names all sit below a menu
                               # *item* rather than below a row.
                               + len(new_plugin.BUILT_LABELS)
                               + len(compiler.BUILT_LABELS)
                               # **`+ len(printer.MENU_ROWS) + len(profiler.MENU_ROWS)` as
                               # of [#502](https://github.com/aseeber/PyFiji/issues/502)**,
                               # two more rows off `NeedsMechanism` and onto `runs` — and
                               # the other two that ticket moved need no term here at all,
                               # which is the thing worth reading. `FFT Options...` is
                               # inside `+ len(fft.BUILT_LABELS)` three screens up, which
                               # went four to five on its own, and
                               # `Reduce Dimensionality...` is inside
                               # `HYPERSTACK_ROWS_317_RUN`, which went one to two. Two of
                               # the four landings are therefore invisible in this
                               # expression's *text* and visible only in its value, which
                               # is exactly what spelling terms as `len()` was for.
                               #
                               # **And the subtraction below stopped being `UNBUILT_ARMS`**,
                               # which is #502's second finding about this expression.
                               # `Set Measurements...` and `Analyze Particles...` also left
                               # `NeedsMechanism` and neither runs, so the bucket went
                               # 7 -> 9 — but neither is inside a plus-side
                               # `len(MENU_ROWS)` term, so subtracting them would take two
                               # rows off `runs` that nothing here had added. The constant's
                               # own comment has the argument; what it means for this line
                               # is that two readings which had agreed for every arrival
                               # since #141 are two numbers now.
                               # **`+ len(stack_writer.MENU_ROWS)` as of [#500](https://github.com/aseeber/PyFiji/issues/500)**,
                               # and it is the smallest term this sum has ever gained: one
                               # row, from a module that declared only a `MENU_GAPS` from
                               # #333 until now. `simple_commands`' three needed no term at
                               # all, because `+ len(simple_commands.BUILT_LABELS)` above
                               # already counts whatever that module declares built — which
                               # is the difference between a plus side read off a
                               # declaration and one read off a literal, and the reason this
                               # expression is written the way it is.
                               # **`+ len(COMMANDS_LANDED_501)` as of
                               # [#501](https://github.com/aseeber/PyFiji/issues/501)**, two
                               # rows off `NeedsMechanism` and onto `runs`, and the **first
                               # term on this side that is not a module's own declaration**.
                               # It cannot be: `commands.BUILT_LABELS` has held `Undo`,
                               # `Open...` and `Image...` since #93 and those three are inside
                               # `RUNNING_ROWS`, so `len(commands.BUILT_LABELS)` here would
                               # count them twice. The constant subtracts them by name; its own
                               # note says why `- len(commands.MENU_GAPS)` on the other side
                               # needed the same repair.
                               #
                               # `Image ▸ Stacks ▸ Stack to Images` is this ticket's third row
                               # and is **not** here: `stack_editor.BUILT_LABELS` counts it
                               # already, because that module's term was spelled as the class
                               # from the start. Two spellings of one landing's rows, and only
                               # one of them needed a constant.
                               + len(printer.MENU_ROWS)
                               + len(profiler.MENU_ROWS)
                               + len(stack_writer.MENU_ROWS)
                               + len(COMMANDS_LANDED_501)
                               # **`+ len(stack_inserter.MENU_ROWS)` as of
                               # [#509](https://github.com/aseeber/PyFiji/issues/509)**, one
                               # row — and it is the **only** term that ticket added, against
                               # six rows landing. The other five are already on this side
                               # and moved without a line being written here:
                               # `simple_commands.BUILT_LABELS` 11 -> 12 and
                               # `gel_analyzer.BUILT_LABELS` 3 -> **7**, because both of those
                               # terms were spelled as the class's own declaration from the
                               # start. This one needs a term because `stack_inserter` had no
                               # term at all — its single row was a `MENU_GAPS` entry, so the
                               # module appeared only on the subtraction side.
                               #
                               # **That asymmetry is the arithmetic's own point made by a
                               # landing rather than by a comment.** A class spelled as
                               # `BUILT_LABELS` costs nothing when its rows land; a class
                               # spelled as `MENU_GAPS` costs an edit on both sides. Four
                               # terms above say a version of this; this is the first ticket
                               # to pay both prices on one commit.
                               #
                               # `UNBUILT_ARMS` is untouched. `IJ_Props.txt`'s `tools_04` is a
                               # bare class name, so there is no argument to have an unbuilt
                               # arm of — `images_to_stack`'s reason exactly — and what the
                               # module refuses now is nothing: #509 deleted its last raise.
                               + len(stack_inserter.MENU_ROWS)
                               # **`+ len(image_properties.MENU_ROWS)` as of
                               # [#525](https://github.com/aseeber/PyFiji/issues/525)**, one
                               # row, and its pair `Edit ▸ Selection ▸ Enlarge...` has **no
                               # term of its own**: `SELECTION_ROWS_314_RUN` above went three
                               # to four when `roi_enlarger` moved from `MENU_GAPS` to
                               # `MENU_ROWS`, so one of the two rows this ticket landed is
                               # invisible in this arithmetic and the other needs a line.
                               # That is #352's finding from the opposite side — there a row
                               # crossing inside an already-counted *class* was invisible,
                               # here it is a row crossing inside an already-counted
                               # *submenu term*.
                               #
                               # `UNBUILT_ARMS` is untouched: `Menus.java:174` registers the
                               # bare class name, so there is no argument to have an unbuilt
                               # arm of, and what the class still refuses — `textValueChanged`
                               # and the `Global` checkbox's three statements — it refuses
                               # **inside a built row**, which is `Add Selection...`'s point
                               # for the umpteenth time.
                               + len(image_properties.MENU_ROWS)
                               # **`+ len(imagej_updater.MENU_ROWS)` as of
                               # [#529](https://github.com/aseeber/PyFiji/issues/529)**, one
                               # row, and it is the **same `len()` on both sides of this
                               # test**: the `NotBuilt` expression subtracts it too, because
                               # the row has not been `NotBuilt` since #315 and the term there
                               # only changed which table it reads. So a reader comparing the
                               # two expressions sees one module named twice, which is correct
                               # and is worth the sentence — the `NotBuilt` side is counting
                               # *"this row is answered"* and this side is counting *"and the
                               # answer runs"*, and #315 bought the first without the second.
                               #
                               # `UNBUILT_ARMS` is untouched and the reason is this class's
                               # own fork: `arg.equals("menus")` separates the two rows
                               # *before* either reaches a table, so `Update ImageJ...` is a
                               # `NoFaithfulForm` row of its own and not an unbuilt arm of
                               # this one. One class, two registrations, and the eleventh
                               # bucket above is where that is asserted from the other end.
                               + len(imagej_updater.MENU_ROWS)
                               # **`+ len(about_box.MENU_ROWS)` as of
                               # [#589](https://github.com/aseeber/PyFiji/issues/589)**, one
                               # row, and it completes the pair the entry above opened:
                               # `Help`'s other row. Same `len()` on both sides of this test
                               # for the same reason, and the same *shape* of landing ten
                               # tickets apart — a row that has been answered since #315
                               # finally running, so the `NotBuilt` side does not move and
                               # this side gains one.
                               #
                               # What makes it worth its own sentence is that the two halves
                               # of #315 were bought by completely unrelated work:
                               # `Refresh Menus` by a menu bar `ui/main_window` can rebuild,
                               # and this one by adding `45` to a font grid and re-running
                               # `tools/roi_bounds_survey.py --measure`. One ticket, one
                               # submenu, two rows, and nothing in common between the two
                               # mechanisms that freed them.
                               + len(about_box.MENU_ROWS)
                               # **`+ len(text_writer.MENU_ROWS)` as of
                               # [#528](https://github.com/aseeber/PyFiji/issues/528)**, and
                               # it is **one** term for a landing of two rows, which is the
                               # point of writing a submenu's rows as `len()`s in the first
                               # place. `Text File... ` is the other row and it needs no term
                               # here at all: `IMPORT_ROWS_331_RUN` above already spells
                               # `len(text_file_reader.MENU_ROWS)`, and that constant moved
                               # from four `len()`s to five in the same commit because the
                               # module's table changed name. So the prediction
                               # `IMPORT_ROWS_331`'s own comment made at #331 — *"the day a
                               # module moves a label from `MENU_GAPS` to `MENU_ROWS` this
                               # total is expected not to move, while the split below does"* —
                               # is what keeps this expression a one-line edit.
                               #
                               # `File ▸ Save As` has no such pair constant, because #333's
                               # two rows were split across the two sides from the start, so
                               # the second row is spelled out here.
                               #
                               # `UNBUILT_ARMS` is untouched: neither class dispatches on its
                               # argument at all. `TextFileReader.run` passes `arg` straight to
                               # a constructor and `TextWriter.run` ignores it, which is the
                               # plainest case on this side — two rows that run, with no arm
                               # either can be wrong about.
                               + len(text_writer.MENU_ROWS)
                               # **`+ ROI_DEFAULTS_ROWS + len(ROI_DEFAULTS_POPUP_ROWS)` as of
                               # [#539](https://github.com/aseeber/PyFiji/issues/539)**, two
                               # rows, and it is `+ len(printer.MENU_ROWS)`'s shape above —
                               # a term that arrived as a `MENU_GAPS`-only subtraction growing
                               # a matching addition — with the complication #302 named.
                               # That entry is spelled as *"the arithmetic's first term where
                               # a class leaves `NotBuilt` entire, refuses at the row, and is
                               # drawn twice"*; it is still drawn twice and it no longer
                               # refuses, so the `NotBuilt` side does not move at all and this
                               # side moves by **two**, where #502's pair of labels moved
                               # printer's and profiler's by one each. It is the first addend
                               # on this side that needs a popup tuple to be right.
                               #
                               # **`ROI_DEFAULTS_ROWS` changed its `len()` and not its value**,
                               # `len(roi_defaults_dialog.MENU_GAPS)` to
                               # `len(roi_defaults_dialog.MENU_ROWS)`, which is #331's
                               # arrangement paying out a third time after #510's and #535's
                               # — and the first of the three where the swap happens on a
                               # *subtraction* term rather than inside a submenu constant.
                               #
                               # `UNBUILT_ARMS` is untouched and that needs the sentence,
                               # because this row **does** have an unbuilt arm:
                               # `dialogItemChanged:58`'s `Roi.setDefaultGroup` above group 0
                               # wants `Roi.getGroupColor`'s Glasbey LUT. It is not an
                               # *argument* arm — `RoiDefaultsDialog.run` ignores `arg`
                               # entirely — so `command_survey.is_built` was never going to be
                               # wrong about it, and `UNBUILT_ARMS` counts rows that read as
                               # running and raise on the argument they are registered with.
                               # This one raises only on a macro key naming a group it is not
                               # already on, which no click and no committed cell supplies.
                               + ROI_DEFAULTS_ROWS
                               + len(ROI_DEFAULTS_POPUP_ROWS)
                               # **`+ len(contrast_adjuster.MENU_ROWS)` as of
                               # [#554](https://github.com/aseeber/PyFiji/issues/554)**,
                               # three rows — the largest single addend this side has taken
                               # from **one object** rather than from one class.
                               # `ij.plugin.frame.ContrastAdjuster` is
                               # `Brightness/Contrast...`, `Window/Level...` and
                               # `Color Balance...` at three arguments, and ij1 answers all
                               # three with the *same* `java.awt.Dialog` re-titled by
                               # `run(String)` (`ContrastAdjuster.java:68-75`). Every earlier
                               # multi-row addend here — `filters3d`'s five, `zoom`'s eight,
                               # `gel_analyzer`'s — is one class building a different thing
                               # per row; this one is one window built three ways, so the
                               # three rows cost a `_build` with three `if`s rather than
                               # three code paths.
                               #
                               # **`MENU_ROWS` and not `BUILT_LABELS` although the module
                               # declares both**, which is the opposite call from the four
                               # `BUILT_LABELS` terms above and is `- UNBUILT_ARMS`' doing
                               # again: the two spellings are *equal* here — all three
                               # labels are built — so the term is written as the table the
                               # subtraction on the other side reads, and the pair of terms
                               # is then visibly the same `len()` on both sides of the
                               # partition. `zoom`'s entry argues the same equality and
                               # chose the other spelling; the difference is that `zoom` has
                               # no `MENU_GAPS` history and this module's other term was one
                               # until this commit.
                               + len(contrast_adjuster.MENU_ROWS)
                               # **`+ len(threshold_adjuster.MENU_ROWS)` as of
                               # [#555](https://github.com/aseeber/PyFiji/issues/555)**, one
                               # row, and it is the term immediately above read at its
                               # smallest: the same submenu, the same AWT superclass, the
                               # same `PlugInDialog` seam, and **one** label instead of
                               # three. So the two consecutive landings bracket what the
                               # addend's size measures — not the window's body (1,224 lines
                               # here against 1,246 there) but how many menu rows ij1 points
                               # at it. `MENU_ROWS` and not `BUILT_LABELS` because this
                               # module declares only the one table.
                               + len(threshold_adjuster.MENU_ROWS)
                               # **`+ len(convolver.MENU_ROWS)` as of
                               # [#562](https://github.com/aseeber/PyFiji/issues/562)** —
                               # one row, and **the ticket's other row is already on this
                               # side without a term of its own.** `Calibrate...` is inside
                               # `ANALYZE_ROWS_301_RUN` four screens down, which is a
                               # `len()` over the same two `MENU_ROWS` tables the #301 term
                               # reads, so giving it a term here as well put the running
                               # total **two** over on a landing that moved two rows. The
                               # first draft of this commit did exactly that and the
                               # assertion caught it at 329 against 330.
                               #
                               # That is the shape this expression's grouped terms exist to
                               # make visible and the one they are easiest to miss: a
                               # submenu term written as a `len()` over a module's tables
                               # **absorbs a landing silently**, and a reader adding a row
                               # has to ask whether some earlier ticket already wrote a
                               # term that counts it. `imagej_updater`'s entry up the file
                               # is the same property read from the other side — a table
                               # change that moves no value.
                               #
                               # `MENU_ROWS` and not `BUILT_LABELS`: the module declares one
                               # table and one label, so `executer.is_built`'s
                               # `built is None` fallthrough answers, and this addend is the
                               # same `len()` the subtraction on the other side stopped
                               # reading on this commit.
                               + len(convolver.MENU_ROWS)
                               # **`+ len(surface_plotter.MENU_ROWS)` as of
                               # [#563](https://github.com/aseeber/PyFiji/issues/563)**, one
                               # row, and it is the entry below's warning answered the other
                               # way: `ANALYZE_ROWS_301_RUN` four screens down reads #301's
                               # four modules and `surface_plotter` is **not** one of them,
                               # so this landing does need a term and the assertion said so
                               # at 331 against 330.
                               #
                               # **The row came off `NeedsMechanism` and not off `NotBuilt`,
                               # and the `- len(surface_plotter.MENU_GAPS)` term up the file
                               # became `- len(surface_plotter.MENU_ROWS)` on the same
                               # commit** — same cardinality, same subtraction, a different
                               # attribute. So the two sides of this file changed spelling
                               # together and only this one changed value, which is the
                               # clearest instance of a distinction four terms above state
                               # in prose: *this* expression counts rows that run and the
                               # one up there counts rows nobody has built, and a row can
                               # sit outside both for as long as it waits on a mechanism.
                               #
                               # `MENU_ROWS` and not `BUILT_LABELS`: one table and one
                               # label, so `executer.is_built`'s `built is None`
                               # fallthrough answers. `UNBUILT_ARMS` is untouched —
                               # `Menus.java:226` hard-codes the row with an empty argument
                               # and `IJ_Props.txt` never names the label, so there is no
                               # argument to have an unbuilt arm of.
                               + len(surface_plotter.MENU_ROWS)
                               # **`+ len(stack_labeler.MENU_ROWS)` as of
                               # [#571](https://github.com/aseeber/PyFiji/issues/571)**,
                               # one row — `Image > Stacks > Label...` — and it does
                               # need a term of its own: the warning two entries up is
                               # about a grouped `len()` silently absorbing a landing,
                               # and `Image > Stacks` has no such grouped term here.
                               # Checked the way that entry says to, by adding the term
                               # and reading the assertion rather than by reasoning
                               # about it.
                               #
                               # `MENU_ROWS` and not `BUILT_LABELS`: one table, one
                               # label, so `executer.is_built`'s `built is None`
                               # fallthrough answers — and this is the same `len()` the
                               # subtraction on the other side started reading on this
                               # commit, which is #563's pairing a second time.
                               + len(stack_labeler.MENU_ROWS)
                               # **`+ len(histogram.MENU_ROWS)` as of
                               # [#569](https://github.com/aseeber/PyFiji/issues/569)**,
                               # one row — `Analyze > Histogram` — and it needs a term of
                               # its own for the same reason the two above it do:
                               # `ANALYZE_ROWS_301_RUN` four screens up is a `len()` over
                               # #301's four modules and `histogram` is not one of them.
                               #
                               # **This is the one term on the list whose row was already
                               # counted on the other side of the expression**, because
                               # `- len(histogram.MENU_GAPS)` became
                               # `- len(histogram.MENU_ROWS)` on the same commit. So the
                               # row's label is read out of the *same dict* twice, once to
                               # keep it off `NotBuilt` and once to put it on `runs`, which
                               # is the pairing #563 introduced and #571 repeated — and it
                               # is why renaming that dict is a two-site edit and the
                               # second site reads as unrelated.
                               + len(histogram.MENU_ROWS)
                               # **`+ len(z_axis_profiler.MENU_ROWS)` as of
                               # [#587](https://github.com/aseeber/PyFiji/issues/587)**, one
                               # row — `Image > Stacks > Plot Z-axis Profile` — and it is
                               # the **second** term on this list whose row is read out of
                               # the same dict on both sides of the expression, after
                               # `histogram`'s two terms up.
                               #
                               # The difference between the two is worth the line.
                               # `histogram`'s pairing happened because `MENU_GAPS` became
                               # `MENU_ROWS` on one commit, so a reader following the rename
                               # finds both sites. Here the module's `MENU_GAPS` was
                               # **deleted** rather than renamed (`stack_plotter.py`'s
                               # arrangement: one label, and it runs), so the subtraction
                               # four screens up had to be re-pointed at a dict that did not
                               # exist on its own terms. A deletion is the harder of the two
                               # to follow and this expression is where it shows.
                               + len(z_axis_profiler.MENU_ROWS)
                               # **[#564](https://github.com/aseeber/PyFiji/issues/564) adds
                               # no term here and that is the finding this expression's
                               # grouped terms exist to produce.** `Analyze Particles...`
                               # runs, and `ANALYZE_ROWS_301_RUN` four screens up already
                               # counts it: that constant is a `len()` over the `MENU_ROWS`
                               # of #301's four modules, and `particle_analyzer`'s has held
                               # the label since #502 made the row `an unbuilt arm`. So the
                               # landing moves `UNBUILT_ARMS` 9 -> 8 and this sum by one,
                               # with nothing written here at all — which is the warning two
                               # terms up read from the other side, and the first time it
                               # has been *obeyed* rather than caught.
                               - OVERCOUNTED_ARMS_IN_THE_RUNS_SUM), (
        "Image Calculator... is built as of #86, the five 3D filters as of #88, "
        "Merge Channels... as of #90, Concatenate... as of #91, Duplicate... as of #94 "
        "— that one twice, on the menu bar and in the ROI popup — "
        "File ▸ New ▸ Image... as of #93, Find Maxima... as of #106, which is the "
        "first PlugInFilter row here rather than a PlugIn, and Gaussian Blur..., "
        "Multiply... and Divide... as of #145, which came off the mechanism bucket "
        "rather than off NotBuilt; Make Binary, Convert to Mask and Apply LUT as of #154, "
        "which are three rows and one observable; Edit > Options > Conversions... as of "
        "#224, which is one row of seven and the other six join the tenth bucket; "
        "all eight Image > Zoom rows as of #295, which is the first class here whose "
        "every argument has a branch; every other running row predates them "
        "— less #141's eleven, seventeen at its peak, thirteen since #303 built "
        "Animator's four and six since #365 discharged Converter's seven, which never ran "
        "and were counted")
    # **The tenth bucket, and asserted three ways because one would be a tautology.** The
    # count, the two classes by name, and the number derived from the declarations themselves.
    #
    # The derivation is what says `classify_row` plumbs `BUILT_LABELS` through to the *rows*
    # rather than merely reading it: eleven labels have to be eleven rows, and a label backing
    # two rows or none would break the equality while leaving both sides individually right.
    # The names are what makes a third class arriving a deliberate edit — `Converter` and,
    # since #224, `Options` are the only two ij1 classes PyFiji has transcribed that dispatch
    # a menu argument into an unbuilt branch, and a `BUILT_LABELS` shrinking is a finding.
    # **`Animator` was the third and #303 finished it**, which is why the dict below has two
    # keys rather than a zero: the comprehension filters `v` out, so a module leaving this
    # bucket leaves the derivation entirely and the count is the only thing that records it.
    # **And `Converter` was the fourth, which #365 finished** — `converter.BUILT_LABELS` is
    # `converter.LABELS` now, so `options` is the only key left and the paragraph above has
    # gone from naming two classes to naming one. That is the second module to leave this
    # bucket the way #303's did, and it is the larger of the two: seven rows rather than four.
    assert counted[command_survey.UNBUILT_ARM] == UNBUILT_ARMS == 8
    # **The filter was `> 1` until [#482](https://github.com/aseeber/PyFiji/issues/482)**,
    # and it made this sum blind to exactly one shape: a module with a **single** row whose
    # arm is unbuilt. `executer` only requires `BUILT_LABELS` of a module registering more
    # than one label, so the derivation borrowed that threshold — and `avi_writer` is the
    # first module to register one row and declare `BUILT_LABELS = ()` on purpose, which
    # made the sum read 6 against a bucket of 7.
    #
    # The gate is the **declaration** now rather than the row count: a module that says which
    # of its labels are built is asked, however many it has. That is the rule `is_built`
    # actually follows, and borrowing a threshold from a different rule is what went wrong.
    per_module = {m.__name__.rsplit(".", 1)[-1]:
                  len(m.MENU_ROWS) - len(m.BUILT_LABELS)
                  for m in executer.command_modules()
                  if (getattr(m, "MENU_ROWS", None)
                      and getattr(m, "BUILT_LABELS", None) is not None)}
    # **Two keys became four with [#502](https://github.com/aseeber/PyFiji/issues/502)**,
    # and the derivation is what separates them into the two kinds the `runs` sum now needs:
    # `options` and `avi_writer` are read by that sum through `len(MENU_ROWS)` and so are
    # over-counted there; `analyzer` is read through `BUILT_LABELS` and `particle_analyzer`
    # is not read at all. `OVERCOUNTED_ARMS_IN_THE_RUNS_SUM` is the first pair's total and
    # this is all four, which is why the two constants disagree and neither is wrong.
    #
    # **Four became three with [#564](https://github.com/aseeber/PyFiji/issues/564)**, and
    # the key that left is the one the paragraph above singled out as *not read at all*:
    # `particle_analyzer.BUILT_LABELS` now names its one label, so the module's `v` is 0 and
    # the comprehension drops it — the same way `animator` and `converter` left this
    # derivation. It leaves by the arm being **written** where those two left by every
    # argument gaining a branch, which is the third distinct way out this dict has had, and
    # it is the only one that moves `UNBUILT_ARMS` without moving
    # `OVERCOUNTED_ARMS_IN_THE_RUNS_SUM` beside it.
    assert {k: v for k, v in per_module.items() if v} == {
        "options": 6, "avi_writer": 1, "analyzer": 1}
    assert sum(per_module.values()) == UNBUILT_ARMS
    assert (per_module["options"] + per_module["avi_writer"]
            == OVERCOUNTED_ARMS_IN_THE_RUNS_SUM), (
        "the compensation is the arms inside a plus-side len(MENU_ROWS) term, derived")
    # **And the mechanism bucket, which nothing asserted until #89.** It was covered only
    # by the sum, which is the shape `measuring.md` warns about: an asymmetric check
    # borrows its direction from whichever side is the reference, and a bucket with no
    # number of its own can absorb a row from either neighbour silently. Every entry is
    # `executer.MECHANISM_GAPS`', and that table's own docstring is the discipline —
    # a label lands there when the arm behind it is transcribed and not before. #95 is what
    # narrowed that sentence from *class* to *arm*: `ImageMath` backs nineteen rows and two of
    # its arms are built, so a class-level rule would have put seventeen inert entries here.
    #
    # **The count is read off the table and no longer also written here.** It said `== 4`, and
    # #143 took the literal out: this test is about the *partition*, so what it has to hold is
    # that the bucket and the table agree, and a ticket that adds a gap should not have to
    # edit a menu test to say so. The equality is stronger than it looks now that the table is
    # assembled from each module's own `MENU_GAPS` — a module naming a label Fiji's command
    # table has not got would grow the table without growing the bucket, and this is what sees
    # that.
    # **`+ len(ANALYZER_POPUP_ROWS)` as of
    # [#327](https://github.com/aseeber/PyFiji/issues/327), and the addend is the finding
    # rather than a repair.** This was an equality for six tickets because every declined
    # label was drawn once; `Measure` is drawn at `Analyze > Measure` and at
    # `<roipopup> > Measure`, and one `MENU_GAPS` entry answers both. So the two sides count
    # different things and always did — the table is keyed by label and the bucket by row —
    # and they agreed only while the two happened to coincide. The addend is spelled as the
    # popup tuple rather than as `1` so that a second such row breaks the arithmetic instead
    # of being absorbed.
    # **`+ len(ROI_DEFAULTS_POPUP_ROWS)` as of
    # [#302](https://github.com/aseeber/PyFiji/issues/302), and it is that prediction firing.**
    # `Roi Defaults...` is the second declined label drawn twice — `Edit > Options` and the
    # same ROI popup — so this arithmetic broke on the commit that registered it rather than
    # absorbing the row, which is exactly what #327's spelling was for. The two addends are
    # now a *population*: every refusing label the tree draws at more than one path.
    # `command_survey.report_mechanism_queue` prints `labels` rather than `rows` for the same
    # reason, and `tests/test_roi_defaults.py` pins the pair from the other side.
    # **~~`+ len(ANALYZER_POPUP_ROWS)`~~ left this side with
    # [#508](https://github.com/aseeber/PyFiji/issues/508)**, and the population shrank for
    # the first time: `Measure` runs, so the refusing labels drawn at more than one path are
    # down to `Roi Defaults...` alone. The addend did not disappear — it moved to the `runs`
    # term, which is what the spelling was always for. A `+ 1` on both sides would have left
    # this edit invisible; the named tuple makes the row's change of bucket readable in the
    # arithmetic itself.
    # **~~`+ len(ROI_DEFAULTS_POPUP_ROWS)`~~ left this side with
    # [#539](https://github.com/aseeber/PyFiji/issues/539), and the population is now
    # *empty*.** `Roi Defaults...` runs, so no refusing label this tree draws sits at more
    # than one path and the two sides count the same thing again — a **label** table and a
    # **row** bucket, equal by coincidence for the second time in this test's life and for
    # the same reason as the first. The equality is therefore back to what it was before
    # #327, and it is back to being the weaker assertion: it will break on the next refusing
    # label drawn twice, which is what both addends existed to make visible rather than
    # absorbable. `command_survey.report_mechanism_queue` still prints `labels` and
    # `tests/test_roi_defaults.py` still pins the population as a **set**, now empty, from
    # the other side — the one place that records that today's agreement is a fact about the
    # queue and not about the derivation.
    assert counted["NeedsMechanism"] == len(executer.MECHANISM_GAPS), (
        "every mechanism gap a command module names is a row of the bare tree, and every "
        "NeedsMechanism row here is one of them — no install, so no script: entries")
    # **Two mechanisms where there was one, which is what a further entry naming something
    # else was predicted to be: a finding.** This assertion read
    # `== {"PlugInFilterRunner"}` and called that "the measured floor under ADR 0014's claim
    # that PlugInFilterRunner is the largest unbuilt one", saying explicitly that a second
    # name would be a finding rather than a regression. #106 is that finding, arrived at from
    # the inside: the runner was built, and the four rows behind it turned out to be waiting
    # on two further mechanisms rather than on nothing.
    #
    # So what is asserted is the **shape of that finding** and not the roster. The roster was
    # frozen here as a set of two, and in four other test files besides; #143 unpinned all
    # five, because *which* mechanism a given row waits on is that row's own test's business
    # (`test_file_saver.py` for `Tiff...`, `test_gaussian_blur.py` and `test_image_math.py` for
    # the three dialogs) and a third name arriving is more of #106's finding rather than a
    # break in this one.
    # **And #145 is the converse finding, which is why this assertion changed rather than
    # being deleted.** It read `len(set(...)) > 1` — #106's *"the queue re-forms behind the
    # next mechanism"*. #145 read the second half of `GUI.newNonBlockingDialog` and found
    # that three of the four rows in the re-formed queue were waiting on **nothing**: the
    # factory's else-arm returns the dialog PyFiji already had. So the bucket went 4 → 1 with
    # no mechanism built, and `> 1` is no longer true of a healthy tree.
    #
    # What survives is the part that discriminates: the bucket is **not empty**, so the
    # partition still has eight live outcomes and a mutation that emptied the table would be
    # caught here rather than only by the sum. When the last entry goes — `Tiff...` on
    # `ij.io.SaveDialog` — this becomes `== 0` and the outcome leaves the partition, which is
    # a deliberate edit and not a silent one.
    # **And #147 took the bucket from one row to twenty-one, which is the first time this
    # table has been used at the scale ADR 0014 predicted for it.** Twenty of
    # `SimpleCommands`' 24 rows land here on **eight** distinct mechanisms, and the largest of
    # them serves seven — so paying it would leave thirteen. That is #106's *"the queue
    # re-forms behind the next one"* measured inside a single class instead of across a map,
    # and it is why the assertion below is still a floor rather than a roster: the count is
    # `len()`'s to answer, and the day `Tiff...` was the only entry is over.
    assert len(executer.MECHANISM_GAPS) >= 1, (
        "#106's finding was that paying PlugInFilterRunner off left a queue behind it; "
        "#145's is that three of those four rows were waiting on a mechanism that already "
        "existed as GUI.newNonBlockingDialog's else-arm; #147's twenty are the other "
        "direction again, on eight mechanisms at once")
    assert all(gap and not gap.endswith(".") for gap in executer.MECHANISM_GAPS.values()), (
        "NeedsMechanism.run reads *PyFiji has no {gap} yet*, so every value is a bare noun "
        "phrase")


#: The backlog's groups, as of #141 — `(parent submenu, measured tier)` pairs over the 370 rows
#: PyFiji shows that do not do their job. **A literal, and it is the ratchet the ticket asked
#: for**: four independent hand reconstructions of this same set from these same two TSVs came
#: back 72, 74, 75 and 78 while map #140 was being charted, and #141's own body predicted 75. The
#: measured answer is 77, so the number was never going to be got right by reading — which is the
#: argument for the query and the reason its output is pinned rather than described.
#:
#: It moves when a row leaves the backlog (a group shrinks, and empties), when a submenu's rows
#: split across tiers, or when the reference gains a row for a label it had none for. All three
#: are deliberate edits.
#:
#: **77 → 76 with [#154](https://github.com/aseeber/PyFiji/issues/154), and the one that emptied
#: is the reason to keep this number.** Three rows left; `Image ▸ Lookup Tables @
#: specimen-dependent` was one of them and had no others, so a group disappeared. That is the
#: first of the three ways above to fire since the count was pinned, and #147 — which took eight
#: times as many rows out — did not fire any of them.
#:
#: **76 → 73 with [#151](https://github.com/aseeber/PyFiji/issues/151), the largest move yet and
#: the only one that took three at once** — because each of the three rows it removed was the
#: sole member of its group: `Edit > Options @ (no reference row)` held only
#: `Memory & Threads...`, `Plugins @ (no reference row)` only `Compile and Run...`, and
#: `Help @ (not measured)` only `Update ImageJ...`. Two of them are the scope floor and one is
#: the ruled row, so this number moving by exactly three is the arithmetic of that decision
#: checked from the group side rather than the row side.
#:
#: **73 → 72 with [#158](https://github.com/aseeber/PyFiji/issues/158)** and **72 → 71 with
#: [#165](https://github.com/aseeber/PyFiji/issues/165), which is a fourth way for this number
#: to move: a group that was never real.** `<roipopup> @ (no reference row)` held three rows
#: whose command is measured — the reference joined on the row's *label*, and a popup item's
#: label is not its command's, so `Add to Overlay` looked up nothing while
#: `Image ▸ Overlay ▸ Add Selection...` sat measured in the same file. `BACKLOG_ROWS` does
#: **not** move with it, which is the shape of this cause and the only one of the four with
#: that signature: no row left the backlog, three rows changed tier, and the group they were
#: keyed under stopped existing.
#:
#: **69 → 68 with [#304](https://github.com/aseeber/PyFiji/issues/304)**, and it is the *first*
#: cause — a group whose every row was built — arriving from a **class** ticket rather than a
#: submenu one. `File > New @ specimen-dependent` held exactly two rows, `Internal Clipboard`
#: and `System Clipboard`, and `ij.plugin.Clipboard` backs both; the class's other four rows are
#: in `Edit`, and one of those (`Paste`) stayed, so neither `Edit` group emptied. That is the
#: unit's own argument running backwards: the ticket rule keys on the **class** precisely
#: because a class's rows scatter across submenus, and here a scattered class happened to own a
#: whole submenu group as a subset. Nothing about it is a coincidence a reader should generalise
#: — it is two rows in one place — but it is the shape `test_the_unit_beats_the_three_it_was
#: _chosen_over` measures, and it moved the submenu rival's score by three.
#: **68 → 67 with [#328](https://github.com/aseeber/PyFiji/issues/328)**, the first cause again
#: and from a class ticket again, so #304's *"first"* above is now a pair rather than a one-off.
#: `Process > Filters @ specimen-dependent` held six rows and `ij.plugin.filter.RankFilters`
#: backs all six; every one of them runs, so the group is gone. Its `Process > Noise` sibling
#: does not go — three rows there, and `Remove Outliers...` stays — which is exactly #304's
#: asymmetry: a class scattered across two submenus empties the group it owns entirely and
#: leaves the one it only shares a survivor with.
#:
#: **What is new is that a group emptying and a submenu ticket *appearing* happened on the same
#: commit.** `Process > Noise @ invariant` gains a ticket line of its own (see `TICKETS_BY_
#: SUBMENU`) because its surviving row stopped being owned by a class ticket, while
#: `Process > Filters @ specimen-dependent` stops existing. Groups and tickets move in opposite
#: directions here, which #304's entry below flagged as the case where the two counts can
#: disagree in direction — this is that case with both halves visible at once.
#:
#: **67 → 66 with [#303](https://github.com/aseeber/PyFiji/issues/303)**, and the cause is the
#: first one a third time: `Image > Stacks > Animation  @ invariant` held exactly one row —
#: `Animation Options...` — and it runs, so the group is gone. Its `Image > Stacks` sibling
#: does not go, for #328's reason exactly: three of that group's rows are `ij.plugin.Animator`'s
#: and the rest are not, so the class empties the submenu it owns alone and leaves the shared
#: one standing. Three class tickets in a row have now moved this number by emptying a
#: single-class group, which is what a `(submenu, tier)` key does that a class key would not.
#:
#: **66 → 65 with [#306](https://github.com/aseeber/PyFiji/issues/306)**, and the cause is the
#: first one a fourth time — but the group that emptied is the only one on this list that no
#: fresh install has. `Plugins > Shortcuts @ specimen-dependent` held exactly three rows,
#: `*Z Project...`, `*Tile` and `*PNG...`, and all three are `plugin00`-`plugin02` of the team's
#: `IJ_Prefs.txt`. So a whole `(submenu, tier)` group came into existence because of one
#: machine's preferences file and has now gone because a two-line `else` was transcribed. Its
#: `Plugins > Shortcuts @ invariant` sibling does not go — `List Shortcuts` is
#: `ij.plugin.CommandLister`'s and the four rows this ticket declined are still in it — which is
#: #328's asymmetry a third time, with the twist that the tier rather than the submenu is what
#: separates the class's own group from the shared one.
#:
#: **65 → 64 with [#326](https://github.com/aseeber/PyFiji/issues/326)**, and the cause is the
#: first one a *fifth* time — and #328's asymmetry a fourth, with the two halves supplied by
#: **one class each rather than by one class and a crowd**. `Window @ specimen-dependent` held
#: exactly `Cascade` and `Tile`, both `ij.plugin.WindowOrganizer`'s, and both run, so the group
#: is gone. `Window @ invariant` held `Show All` and `Main Window [enter]` — also this class's,
#: also running — and it stays, on the strength of `Put Behind [tab]` alone: one row, whose
#: class is `ij.plugin.Commands` and whose sentence is #305's `NeedsMechanism`. So a submenu
#: that is *entirely* one class's at one tier survives at the other tier by a single row of
#: another class, which is the narrowest margin any of these five entries has turned on.
#:
#: **64 → 63 with [#372](https://github.com/aseeber/PyFiji/issues/372)**, and the cause is the
#: first one a *sixth* time — `Image > Lookup Tables @ invariant` held exactly
#: `ij.plugin.LutLoader`'s thirteen palette rows and all thirteen run. What is new is **why**
#: the group was that small: at this ADR 0017 tier there is no install, so `Menus.addLuts`
#: contributes none of the 36 `.lut` file rows `docs/wayfinder/luts-listing.tsv` records, and
#: every one of those would still be in the backlog on `Executer.loadLut`'s rung. So this group
#: is empty here and 36 rows deep against a real install — the only entry on this list whose
#: move depends on which of ADR 0017's two tiers the count was taken at. `Apply LUT` is the
#: submenu's other row and it is `ij.plugin.filter.LutApplier`'s, specimen-dependent and
#: running since #154, so it was never in this group either.
#:
#: **63 → 61 with [#365](https://github.com/aseeber/PyFiji/issues/365), and it is the only
#: entry on this list that takes TWO groups at once.** `ij.plugin.Converter` is the whole of
#: `Image > Type`'s backlog at *both* tiers — five `invariant` rows and two
#: `specimen-dependent` — and all seven now run, so both groups empty on one commit. Every
#: earlier entry here moved the count by one because a class spanning two tiers had left rows
#: behind in one of them; this class spanned two tiers and left none. That is also why the
#: ticket unit was `ij.plugin.Converter @ all tiers` rather than two submenu tickets: ADR 0014
#: makes a spanning class its own unit precisely so that the two groups fall together.
#:
#: **61 → 59 with [#412](https://github.com/aseeber/PyFiji/issues/412), and it is the second
#: entry to take two groups at once — for the same structural reason and on a bigger class.**
#: `ij.plugin.filter.Binary`'s nine rows are eight `specimen-dependent` and one `invariant`,
#: all in `Process > Binary`, so the class spans two tiers inside **one** submenu where
#: #365's `ij.plugin.Converter` spanned two tiers inside `Image > Type`. Both groups empty
#: together because the class is the unit, which is ADR 0014's rule doing exactly what #365's
#: entry says it is for. What the two cases do not share is the evidence: #365's seven rows
#: all did work, and eight of these nine never got past a guard on either specimen.
#:
#: **59 → 58 with [#337](https://github.com/aseeber/PyFiji/issues/337)**, one group, by the
#: only route a group can go: `Image > Stacks @ invariant` held one backlog row and that row
#: was answered. The two entries above both took **two** groups because a class spanned two
#: tiers; this one is the floor case, where the group is one row deep and the class backs
#: nothing else — so the group, the ticket and the row are the same thing counted three ways.
#:
#: **58 → 56 with [#433](https://github.com/aseeber/PyFiji/issues/433), the third entry to
#: take two groups at once.** `ij.plugin.filter.Shadows`' nine rows are eight
#: `specimen-dependent` and one `invariant`, all in `Process > Shadows` — the same shape as
#: #412's `Binary` one submenu over, and the same reason both groups fall together: the
#: class is the unit. What it adds to #412's entry is that `IJ_Props.txt:256-265` gives this
#: submenu **nine rows and a separator and nothing else**, so one class answering is the
#: whole of `Process > Shadows` leaving rather than a tier of it. `Process > Binary` needed
#: `ij.plugin.filter.EDM`'s rows as well as #412's before its own count reached zero.
#: 56 -> 55 with [#426](https://github.com/aseeber/PyFiji/issues/426), and it is the group
#: pin's own point arriving: `BACKLOG_ROWS` has fallen on nine of the last ten landings and
#: this one is the first in five where a **group empties**. `Edit @ specimen-dependent` held
#: `Clear`, `Clear Outside`, `Fill` and `Draw` and nothing else, so discharging `Filler`
#: takes the key with them. `Edit` is still in the backlog — at `invariant`, for rows of
#: other classes — and `Analyze` keeps both of its groups, `Label` being one
#: specimen-dependent row among several.
#:
#: So the two pins move by five and by one on the same commit, which is what a *class*
#: ticket looks like when its rows happen to fill a submenu's tier: #412's `Binary` emptied
#: two groups with nine rows and this one empties one with four.
#:
#: **55 -> 54 with [#432](https://github.com/aseeber/PyFiji/issues/432), and it is #337's
#: floor case a second time: one group, one row.** `Process > Noise @ specimen-dependent`
#: held `Salt and Pepper` and nothing else — `Add Noise` and `Add Specified Noise...` went
#: with #427, `Despeckle` and `Remove NaNs...` are `rank_filters`', and the submenu's sixth
#: row (`Remove Outliers...`) is at the **invariant** tier under its own key.
#:
#: What it adds to #337's entry is that the group and the ticket are **not** the same thing
#: here, where #337's were. That row's ticket is `ij.plugin.filter.SaltAndPepper @ all
#: tiers` — a *class* ticket, lifted out of this group by ADR 0014:141's reference rule
#: rather than by #142's spanning clause — so this pin falls by one and
#: `TICKETS_BY_SUBMENU` does not move at all. A backlog group is a partition of the rows and
#: the ticket queue is a different one; #337's floor case had them agree and this one is
#: where they come apart. See the #432 entry under `TICKETS`.
#: **54 -> 53 with [#379](https://github.com/aseeber/PyFiji/issues/379), and it is #432's
#: entry above repeating one landing later: one group, one row, and the group and the ticket
#: are not the same thing.** `Image @ specimen-dependent` held `Scale...` and nothing else —
#: `Image`'s other unbuilt rows are invariant or sit in submenus with their own keys — so
#: this pin falls by one while `TICKETS_BY_SUBMENU` does not move at all. The row's ticket is
#: `ij.plugin.Scaler @ all tiers`, lifted out by ADR 0014:141's reference rule exactly as
#: #432's was.
#:
#: Twice running is what turns #432's sentence into a rule: **the backlog's groups and the
#: ticket queue are two different partitions of the same rows, and a specimen-dependent row
#: whose class backs only it empties a group without emptying a submenu ticket.** Every
#: landing of that shape from here will move this pin and leave `TICKETS_BY_SUBMENU` alone.
#: **Unmoved at 53 by [#392](https://github.com/aseeber/PyFiji/issues/392), and the sentence
#: above predicted otherwise.** It says *every landing of that shape from here will move this
#: pin*; #392 is exactly that shape — a specimen-dependent row whose class backs only it,
#: lifted out by ADR 0014:141 — and the pin did not move, because a **group** is a
#: `(submenu, tier)` key and not a class. `Image > Stacks @ specimen-dependent` still holds
#: `Reslice [/]...`, `Z Project...`'s neighbours and the rest of that submenu's unbuilt rows,
#: where `Image @ specimen-dependent` had only `Scale...` left in it.
#:
#: So the rule that survives two landings is the narrower one: a class ticket of this shape
#: always moves `TICKETS` and `TICKETS_BY_CLASS` and never `TICKETS_BY_SUBMENU`, and whether
#: it moves *this* pin depends on what else is left in its submenu at that tier. The wider
#: sentence above is left standing with this correction under it rather than rewritten,
#: because a prediction that failed is worth more where it was made.
#:
#: **Unmoved at 53 by [#366](https://github.com/aseeber/PyFiji/issues/366) as well**, the
#: narrower rule's third instance and the second one where it predicts the answer rather
#: than records it: `Process > Filters @ specimen-dependent` still holds `Convolve...`'s
#: neighbours and the rest of that submenu's unbuilt rows, so taking
#: `Gaussian Blur 3D...` out of it empties nothing. Two landings of this shape have now
#: moved the pin and two have not, and which it is has never once depended on the class.
#:
#: **53 -> 52 with [#411](https://github.com/aseeber/PyFiji/issues/411)**, the narrower
#: rule's fourth instance and the third time it has predicted the answer rather than
#: recorded it. `Process @ specimen-dependent` -- the **top-level** `Process` menu, not one
#: of its eight submenus -- held `Subtract Background...` and nothing else, because every
#: other unbuilt row sitting directly on that menu is invariant or has a submenu key of its
#: own. So the key empties and `TICKETS_BY_SUBMENU` does not move, which is `Image
#: @ specimen-dependent`'s shape from #379 one menu over. Three landings of this shape have
#: now moved the pin and two have not.
#:
#: **52 -> 51 with [#371](https://github.com/aseeber/PyFiji/issues/371)**, the narrower rule's
#: fifth instance and the fourth time it has predicted the answer rather than recorded it.
#: `Image > Color @ specimen-dependent` held `Edit LUT...` and nothing else — #335 built or
#: ruled every invariant row of that submenu and #357 took `Make Composite` out of this key,
#: so the last landing left one row behind and this one takes it. Four landings of this shape
#: have now moved the pin and two have not, and which it is has still never depended on the
#: class: it depends on whether the *previous* ticket on that submenu emptied it to one.#: **51 -> 50 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, one group, and
#: it is the first in this block to empty because a row **changed arm-reading** rather than
#: because anything was built. `Process > FFT @ invariant` held `FFT Options...` and nothing
#: else; that row's `MENU_GAPS` entry named `GridBagLayout's column-growth pass`, no
#: statement of `ij1/fft.py` ever raised it, and the layout it named is never asked on the
#: arm the reference took -- so the row ran the moment the entry came out.
#:
#: `Process > FFT` keeps its **ticket** (`TICKETS_BY_SUBMENU` unmoved at 21, a nineteenth
#: consecutive time) because the submenu still has a `specimen-dependent` group, which is
#: #371's entry under `TICKETS` read from the other side: there a submenu emptied to zero
#: and the ticket count held because the rows were class-keyed; here a *tier* empties and
#: the ticket holds because the key is the submenu and not the pair. Two different reasons
#: for the same stillness, one screen apart.
#:
#: The other three rows #502 moved onto `runs` empty no group: `File`, `Edit > Options` and
#: `Image > Hyperstacks` each keep invariant rows of other classes.
#:
#: **50 -> 48 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, two groups, and both are
#: `File > Show Folder`'s: `Home` is `specimen-dependent` and `Image` and `temp` are
#: `invariant`, so one submenu emptying takes a group on each tier. The entries above
#: are each a single group going on a single ticket; this is the first where a
#: *submenu* leaves the backlog entirely, and the pair of keys is what that looks like
#: in a table keyed by (submenu, tier).
#:
#: The fourth row that ticket moved onto `runs` empties no group:
#: `File > Save As` keeps invariant rows of eight other classes.
#: **48 -> 45 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, three groups
#: against six rows, which is the largest group fall since #500's two and has a different
#: cause from every entry above: this ticket emptied **three whole submenus at a tier**
#: rather than shrinking any. `Help > About Plugins @ invariant` loses its only row;
#: `Image > Stacks > Tools  @ invariant` loses `Insert...`, the last of that submenu's two
#: after #336 landed the other; and `Analyze > Gels @ invariant` loses **all four** of its
#: rows at once, because every row `ij.plugin.GelAnalyzer` had in the backlog was one of the
#: four. A class emptying a group is in the ledger above; a class emptying a group by having
#: its whole backlog presence land on one commit is not, and it is what a mechanism named at
#: the wrong level costs when it is finally read right.
#: **45 -> 44 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, one group against
#: five rows, and the arithmetic is the *opposite* of the entry above: #509 emptied three
#: whole submenus at a tier with six rows, and this ticket's five land in four groups and
#: empty exactly one. `Image > Transform @ invariant` loses `Results to Image`, its last
#: backlog row. The other four each leave a group that survives on somebody else --
#: `File > Import @ invariant` keeps `ij.plugin.URLOpener`'s rows, `Image > Transform @
#: specimen-dependent` keeps `ij.plugin.StackReverser`'s, and `Analyze > Tools @
#: specimen-dependent` keeps the rest of that submenu. So a ticket can take five rows out of
#: the backlog and one line out of this count, which is the clearest statement this ledger has
#: that a group is a property of the *submenu* and never of the ticket that empties it.
#: **44 -> 43 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one group against
#: **one** row, which is the entry above at its other extreme: there five rows emptied one
#: group, here one row empties one. `File @ specimen-dependent` held `File > Save` and nothing
#: else, so the row and the line go together -- the only shape in this ledger where the two
#: counts move in lockstep, and the reason it is rare is that a backlog group usually survives
#: on somebody else.
#: **43 -> 42 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one group against
#: **two** rows, and it is the #517 shape again from the other class:
#: `Process > Math @ invariant` held `NaN Background` and nothing else, so that row and the
#: line go together, while `Measure Overlay` leaves `Image > Overlay @ invariant` with four
#: rows still in it. Two rows, one group, and which of the two emptied anything is a fact
#: about where they sat rather than about what either one needed.
#: **42 -> 41 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one group against
#: **one** row, which is #517's `File @ specimen-dependent` shape a third time:
#: `Edit @ invariant` held `Edit > Paste` and nothing else, so the row and the line go
#: together. Three entries in a row have now been of that shape where the ledger above calls
#: it *rare*, and the reason it keeps happening at the top level of a menu is structural
#: rather than coincidental: `Edit`'s other backlog rows all sit in its **submenus**
#: (`Edit > Selection`, `Edit > Options`), which are separate keys, so the bare `Edit` group
#: was one row deep from the day it was first counted. A group keyed by submenu is shallowest
#: exactly where the menu has children.
#: **41 -> 40 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, one group against
#: **two** rows, derived rather than attributed: `rows left: ['File > Import > Text File... ',
#: 'File > Save As > Text...']`, `groups left: [('File > Save As', 'invariant')]`.
#:
#: **And it is the sentence three entries above being right about the wrong submenu.**
#: `File > Save As @ invariant` was `File > Import @ invariant`'s opposite: the first held
#: `Text...` and nothing else — seventeen ij1-backed rows in that submenu and only one of them
#: at the invariant tier — while the second keeps `ij.plugin.URLOpener`'s rows and survives
#: `Text File... ` leaving. So a submenu with **seventeen** rows loses its group to one
#: departure and a submenu with seven does not, which is the clearest refutation this ledger
#: has of *a big submenu has a deep group*: the group is keyed by submenu **and tier**, and a
#: tier is a property of what the reference measured rather than of how many rows there are.
#:
#: **40 -> 39 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and the group that
#: empties is `Image > Overlay @ specimen-dependent`. `ij.plugin.OverlayCommands` keeps three
#: backlog rows in that same submenu and they are all at a different tier, so a submenu with
#: thirteen ij1-backed rows loses a group while staying in the backlog — the entry above's
#: finding from the other side: there the tier saved a group a big submenu would have lost,
#: here the tier **is** what the group was made of.
#:
#: Every figure in this paragraph was **derived** by putting the row back — `MENU_GAPS`,
#: `MECHANISM_GAPS` and `COMMANDS` restored in memory and the window rebuilt — rather than
#: attributed, which #528's entry asks for and which this landing needed: the first draft of
#: this comment named the wrong tier and the wrong key.
#:
#: **39 unmoved with [#537](https://github.com/aseeber/PyFiji/issues/537)**, which takes
#: **three** rows out of the backlog and empties no key. Every fall this pin has recorded
#: came from a one-row or two-row landing against a key that happened to be that deep; this
#: one is three rows deep and both its keys — `Analyze > Tools @ invariant` and
#: `Image > Overlay @ invariant` — keep two rows each. So the ledger now has its cleanest
#: statement of what this count is not: it is not a measure of how much a landing moved.
#:
#: **37 -> 36 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, after seven
#: consecutive landings held it, and the fall is **one of the landing's two rows**.
#: `Remove Outliers...` was the only backlog row in `Process > Noise @ invariant` and the
#: key empties; `Gamma...` was one of two in `Process > Math @ specimen-dependent` and that
#: key keeps `Macro...`. So a two-row landing moved this pin by one, and the entry above --
#: *it is not a measure of how much a landing moved* -- gets its sharpest case yet: the two
#: rows are the same size, left on the same commit, and one of them is invisible here.
#: Derived by listing the surviving `Process` keys rather than attributed.
#:
#: **36 -> 35 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, a **three**-row
#: landing that empties one key — and it is the first entry in this ledger where the two keys
#: involved are the *same submenu at two tiers*. `Image > Adjust @ invariant` held
#: `Brightness/Contrast...` and `Window/Level...` and nothing else, so it goes;
#: `Image > Adjust @ specimen-dependent` held `Color Balance...` and `Threshold...` and keeps
#: the second. One submenu, three rows out, one group.
#:
#: Which is the #537 entry above answered rather than repeated. That one said this count *is
#: not a measure of how much a landing moved* and proved it with three rows across two
#: submenus that moved nothing; this is three rows in **one** submenu that move it by one,
#: because the tier splits them 2 + 1 and only the pure key empties. So the thing the count
#: actually tracks is now stated positively: a group is a `(submenu, tier)` pair, and a
#: landing moves this pin by however many of those pairs it exhausts — which is bounded above
#: by the number of distinct tiers its rows carry and has nothing to do with how many rows
#: there are. Derived by listing the surviving `Image` keys rather than attributed:
#: `[('Image', 'invariant'), ('Image > Adjust', 'specimen-dependent')]`.
#:
#: **34 -> 33 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, a two-row landing
#: that empties one key — and the two rows are in **different submenus at different tiers**,
#: which is a combination this ledger has not had. `Process > Filters @ specimen-dependent`
#: held `Convolve...` and nothing else and goes; `Analyze @ invariant` held `Calibrate...`
#: and two others and keeps them. So the pin falls by one on a landing where *one* row's key
#: emptied and the other's did not, and neither row knew anything about the other's submenu.
#:
#: Read against the #554 entry above, the pair brackets what this count can and cannot be
#: told from: there, three rows in **one** submenu moved it by one because the tier split
#: them; here, two rows in **two** submenus moved it by one because the submenus were
#: different sizes. Both are *one*, and the two causes have nothing in common. The honest
#: reading remains the positive one #554 wrote: this pin counts `(submenu, tier)` pairs a
#: landing exhausts, and nothing about the landing's shape predicts it. Derived by listing
#: the surviving `Process` and `Analyze` keys rather than attributed.
#:
#: **33 -> 32 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and it is the
#: first fall since #562. `Analyze @ specimen-dependent` empties: `Surface Plot...` left it
#: at #563 and `Plot Profile` was the last row under the key. A group falls when the key
#: runs out of rows, which is the only thing this pin says and the thing eight consecutive
#: one-row landings could not make it say.
#:
#: **32 -> 31 with [#578](https://github.com/aseeber/PyFiji/issues/578)** and
#: **31 -> 30 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, which makes
#: **three consecutive landings each emptying one key** after eight that could not move this
#: pin at all. `Process @ specimen-dependent` went to `Macro...`; `Image > Hyperstacks @
#: invariant` goes to `Stack to Hyperstack...`.
#:
#: What the third adds is the only thing about this submenu worth recording here: it is the
#: **whole submenu**. `Image ▸ Hyperstacks` draws three rows, all invariant, so one key held
#: every backlog row it ever had — and the key empties on the landing that builds the last
#: of them. Read against #554's positive statement (*a landing moves this pin by however many
#: `(submenu, tier)` pairs it exhausts, bounded above by the number of distinct tiers its
#: rows carry*), this is that bound at its minimum: one tier across the whole submenu means
#: the submenu and the group are the same object, and the pin could not have moved by more
#: than one however many rows had landed together.
#:
#: **30 -> 29 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one row and one
#: key: `Image > Stacks > Tools  @ specimen-dependent` held `Plot XY Profile` and nothing
#: else. That is the #581 entry's plain reading paid out in the other direction one landing
#: later — *whether a row is the last under its key is a fact about the other rows in its
#: submenu*, and `Image > Stacks > Tools ` has three answered rows and no other unbuilt one
#: at this tier. The submenu itself survives, because `docs/wayfinder/stacks-tools-rows.md`'s
#: remaining rows sit at a different tier.
#:
#: **29 -> 28 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one row and one
#: key again: `Analyze > Tools @ invariant` held `Curve Fitting...` and nothing else. The
#: submenu itself survives, because the one backlog row it has left — `Calibration Bar...` —
#: sits at `specimen-dependent`. So the entry above's reading holds a third time and from the
#: opposite side of the same landing: the group key died because of the *other* rows in this
#: submenu, and the **class** key did not die at all (`TICKETS_BY_CLASS` is flat), which is
#: the first landing here where those two answers disagree in this direction.
#:
#: **30 -> 29 with [#581](https://github.com/aseeber/PyFiji/issues/581) and 28 -> 27
#: with [#589](https://github.com/aseeber/PyFiji/issues/589)**, which empties
#: `Help @ invariant` -- see `BACKLOG_ROWS` below for why the whole submenu went with
#: one row, and for the wrong prediction this pin refuted on the way.
#: **FLAT at 27 with [#597](https://github.com/aseeber/PyFiji/issues/597)** while
#: `BACKLOG_ROWS` falls by one, and the flatness is the finding rather than the quiet. A
#: first draft of this entry predicted 27 -> 26 on the reading that `Record...` was the last
#: refusing row of `Plugins @ Macros`, and it is: all three rows of that submenu now run.
#: The group survives anyway, because `backlog_groups` keys on **(submenu, tier)** and not on
#: the submenu — `Plugins @ Macros` has rows at more than one tier, and emptying one of them
#: leaves the others. So a submenu going entirely green moves this count by however many
#: tiers it had, which can be zero, and the count below is the one that says a *row* left.
BACKLOG_GROUPS = 27
#: 370 until #147, which took `SimpleCommands`' 24 out. **The group count did not move**, and
#: that is the interesting half: twenty of the 24 became `NeedsMechanism`, which
#: `command_survey.is_built` still calls unbuilt, so they are the same rows in the same groups
#: under a different bucket. Only the four that *run* left, and none of them was the last row of
#: its group. See the ninety-fourth caution — a refused row stays in the backlog.
#:
#: **71 → 69 with [#295](https://github.com/aseeber/PyFiji/issues/295), and it is the first
#: time this number has moved by two on one submenu.** `Image ▸ Zoom` is one submenu at
#: *two* measured tiers — four invariant rows and four specimen-dependent ones — so its eight
#: rows were two groups, and building all eight emptied both. The four causes above are a
#: group emptying, the scope floor, a ruled row and a group that was never real; this is the
#: first one that is simply the whole of a submenu, and it moves `BACKLOG_ROWS` with it, which
#: `#165`'s cause does not.
#:
#: 366 → 363 with #154, whose three rows all run and so all leave.
#:
#: **363 → 360 with [#151](https://github.com/aseeber/PyFiji/issues/151), and it is the first
#: time rows left without being built.** Two are the scope floor — `Plugins ▸ Compile and Run...`
#: and `Edit ▸ Options ▸ Memory & Threads...`, which `IJ_Props.txt` gives `ij.plugin.*` classes
#: and the install retargets to `sc.fiji.compat`, so `kind_of` calls them Fiji's and map #140
#: delegates them to the plugin arm. The third is `Help ▸ Update ImageJ...`, ruled
#: `NoFaithfulForm`: it is still in `PARTITION` and no longer in `BACKLOG`, which is the whole
#: of *435 to build, 436 to answer*. So the ninety-fourth caution above still holds — a
#: **refused** row stays in the backlog — and this is the one refusal it does not hold for.
#:
#: **360 → 352 with [#158](https://github.com/aseeber/PyFiji/issues/158), and eight is the largest
#: drop this constant has recorded.** Not because it built the most: it built one door,
#: `ij1/outside.py`, and the eight rows are on **two** classes that had nothing else in common —
#: four `File ▸ Show Folder` rows whose folder `IJ.getDirectory` can name, and all four `Help`
#: rows of `ij.plugin.BrowserLauncher`. That is the mechanism-versus-class distinction ADR 0014
#: draws, measured for the first time from the backlog's side: a class ticket takes its own rows
#: out of `NotBuilt` and leaves most of them refusing, and a mechanism ticket takes rows out of
#: the backlog across every class that was queued behind it.
#:
#: **352 → 351 with [#224](https://github.com/aseeber/PyFiji/issues/224), and one is the
#: smallest drop this constant has recorded against a ticket that added a whole class.** Seven
#: `Edit ▸ Options` rows left `NotBuilt` and **six of them stayed in the backlog**, because a
#: refused row is still unbuilt — the ninety-fourth caution, arriving from the direction that
#: makes it concrete. The `--pane tickets` line for `ij.plugin.Options` shrinks from seven rows
#: to six rather than disappearing, which is exactly what #147 said to expect and not what a
#: reader of *"the class is transcribed"* would predict.
#:
#: **351 → 343 with [#295](https://github.com/aseeber/PyFiji/issues/295), and it is the first
#: drop that is exactly the ticket's own row count.** Every previous move had a residue to
#: explain — #158's eight came off two unrelated classes, #224's seven left six behind — and
#: `ij.plugin.Zoom`'s eight left none, because all eight of its labels run. That is the shape
#: `--pane tickets`' *"the backlog falls by exactly N"* promises and the first time a row
#: ticket has been able to keep it: a class whose every argument has a branch.
#:
#: **343 → 340 with [#290](https://github.com/aseeber/PyFiji/issues/290), which is #295's
#: opposite and #224's shape at a wider split.** `ij.plugin.GelAnalyzer`'s seven rows left
#: `NotBuilt`, **three** of them left the backlog and four stayed as `NeedsMechanism`, so
#: `--pane tickets` shrinks this ticket from seven rows to four rather than dropping it. The
#: interesting half is *which* four: reading the class says they are queued behind
#: `ij.gui.ProfilePlot`, and reading the reference says three of them never reach it — they
#: land in a guard whose whole body is `IJ.showMessage`. So the residue this move leaves is a
#: mechanism the class's own source does not advertise, which is the direction #158's finding
#: runs in and the reason a class ticket's residue is worth reading rather than counting.
#:
#: **340 → 335 with [#304](https://github.com/aseeber/PyFiji/issues/304)**, five of six, and the
#: residue is one row. `ij.plugin.Clipboard`'s six left `NotBuilt`; `Edit ▸ Paste` stayed as
#: `NeedsMechanism`, so the ticket shrinks from six rows to one rather than dropping.
#:
#: **What is worth reading rather than counting here is which row it is.** #290's residue was
#: the three rows a reading of the *class* would have got wrong; this one is the row a reading
#: of the class cannot see at all. `Clipboard.java` holds no mechanism gap — every one of its
#: six arms is ordinary — and `Edit ▸ Paste`'s gap is one Java call further down, in
#: `ImagePlus.paste`, whose clicked arm is `Roi.startPaste`. Three tickets in a row have now
#: found the residue somewhere the class's own source does not advertise, and the three places
#: are different: #158's was another class, #290's was a guard the source hides behind a
#: dialog, #304's is a callee.
#:
#: **335 → 321 with [#307](https://github.com/aseeber/PyFiji/issues/307)**, fourteen of
#: seventeen, and it is the largest single fall this number has taken — larger than #147's
#: twenty-four-row class, because that one left twenty rows behind and this one leaves three.
#:
#: **The residue is the fourth different place in four tickets, and it is the first that is
#: not in ij1 at all.** #158's was another class, #290's a guard, #304's a callee; two of
#: these three were *PyFiji's own architecture*: one named a slider widget this project
#: had not built, one named a threshold that ij1 keeps on the `ImageProcessor` and
#: **ADR 0007 deliberately moved to the `ImagePlus`**, and only `Macro...` named a piece of
#: ij1. **All three have since been paid** — #518, #556 and
#: [#578](https://github.com/aseeber/PyFiji/issues/578) — and the residue reading survives
#: them: the one that named a piece of ij1 is the one that cost eleven modules, and the two
#: that named this repo's own decisions each cost one. So a class ticket's residue can be a decision this repo
#: made rather than a corner of the source, and no amount of reading `ImageMath.java` would
#: have predicted two of the three.
#:
#: **321 → 315 with [#288](https://github.com/aseeber/PyFiji/issues/288)**, six of fourteen,
#: and it is the **smallest ratio any class ticket has posted** — the first where the residue
#: is larger than the fall. `ij.plugin.OverlayCommands`' fourteen rows all left `NotBuilt`;
#: eight stayed as `NeedsMechanism`, so `--pane tickets` shrinks this ticket from fourteen
#: rows to eight rather than dropping it.
#:
#: **The residue is a fifth place and it is the plainest of the five: four whole collaborator
#: classes.** #158's was another class, #290's a guard, #304's a callee, #307's this repo's
#: own architecture — and each of those was something a reading of the class's source would
#: have missed. This one is the opposite: `OverlayCommands.java` names `ImageRoi`,
#: `RoiManager`, `RoiProperties` and `ImagePlus.flatten` in as many words, and the count was
#: readable off the imports. What made it worth a ticket anyway is that reading the class
#: cannot tell you *which* of the thirteen arms those four block, because three of them are
#: reached through a `!=null` guard whose false arm is the one every PyFiji session takes —
#: `hide`, `show` and `toggle` all name `RoiManager` and all three run.
#:
#: So four tickets in a row found the residue somewhere the source does not advertise and the
#: fifth found it exactly where the source says it is; what stayed constant is that the split
#: between the two came from the *reference* and not from the reading.
#:
#: **315 → 306 with [#328](https://github.com/aseeber/PyFiji/issues/328)**, nine of ten, and it
#: is the **largest ratio any class ticket has posted** — the mirror of #288's line above, and
#: the two are worth reading as a pair because they are the same shape of ticket at opposite
#: ends. `ij.plugin.filter.RankFilters`' ten rows all left `NotBuilt`; **one** stayed, as
#: `NeedsMechanism`, so `--pane tickets` shrinks this ticket from ten rows to one rather than
#: dropping it.
#:
#: **The residue is not a sixth place — it is #307's, exactly.** ~~`Remove Outliers...` waits on
#: `GenericDialog.addSlider`, the same unbuilt widget `Process ▸ Math ▸ Gamma...` has waited on
#: since #307~~, which is the first time a class ticket's residue has landed somewhere another
#: ticket's already was. That is what a mechanism queue is *for*: the six residues before this
#: one each named something new, and the seventh named something with a queue entry already, so
#: ~~the day the slider lands two classes' last rows turn green together~~.
#:
#: **It took two days and not one** ([#545](https://github.com/aseeber/PyFiji/issues/545),
#: then [#556](https://github.com/aseeber/PyFiji/issues/556)), and the paragraph above is
#: exactly why that is worth recording: a residue that lands on an existing queue entry is
#: cheap *if the entry names what binds the row*, and both of these named a widget standing in
#: front of something else. Two classes' last rows did turn green together — on the commit
#: after the one everybody expected.
#: **306 -> 304 with [#327](https://github.com/aseeber/PyFiji/issues/327)**, and the two
#: are `Analyze > Summarize` and `Analyze > Clear Results` — the whole of a five-row class
#: ticket, whose other three refuse by naming a mechanism and so stay here. The
#: ninety-fourth caution again, and the sharpest case of it yet: the ticket is *finished*
#: by `destination_check` and moves this number by two of its five rows.
#:
#: **304 -> 300 with [#303](https://github.com/aseeber/PyFiji/issues/303)**, four of four,
#: and it is the **first class ticket with no residue at all** — every row it owned runs, so
#: `--pane tickets` drops the ticket rather than shrinking it, and this number falls by
#: exactly the row count for the first time since the promise `--pane tickets` prints was
#: written. Seven tickets in a row had left something behind and each was worth reading;
#: this one is worth reading for the opposite reason.
#:
#: **What made a residue avoidable here is that the four rows were not `NotBuilt`.** Every
#: class ticket above began with a class PyFiji had never read, so its rows arrived carrying
#: whatever its collaborators cost. `ij.plugin.Animator` was **half transcribed** — #38 built
#: `start` and `stop` and declared the other four in `BUILT_LABELS`' complement — so these
#: four sat in the survey's `an unbuilt arm` bucket, which by that bucket's own definition is
#: *one more branch of a class already here*. A bucket that says the work is bounded turns
#: out to have been telling the truth, which is the one thing about it nothing had tested.
#:
#: **300 -> 297 with [#306](https://github.com/aseeber/PyFiji/issues/306)**, three of seven, and
#: the residue is a **sixth** place: not a collaborator class, a guard, a callee, an architecture
#: or a widget, but a *moment*. `Menus.installPlugin` is transcribed line for line and
#: `Add Shortcut...` still cannot work, because `ui/main_window` reads ij1's menu tree once and
#: the row this command adds arrives after the reading. So the residue here is the only one of
#: the six that a reader of `ij1/` cannot find at all — nothing in `Hotkeys.java` or
#: `Menus.java` is missing, and the two rows wait on when PyFiji looks rather than on what it
#: has.
#:
#: **And the three that fall are the first to fall by delegation.** `Hotkeys.run`'s `else` is
#: `new Executer(arg); e.run()`, so `*Z Project...`, `*Tile` and `*PNG...` are rows whose whole
#: behaviour is another row's; two of the three still refuse, with the sentences of
#: `Window > Tile` and `File > Save As > PNG...`. This number therefore falls by three rows that
#: a user can click and be refused on — which is not a defect in the number: those two gaps are
#: counted, once, under the rows that own them. The alternative was counting one gap twice.
#: **297 -> 294 with [#324](https://github.com/aseeber/PyFiji/issues/324)**, three of five, and
#: the residue is two rows on two mechanisms — one of them a **seventh** place, and it is not
#: in ij1 at all. At #324 `FFT` was behind `ij.process.FHT`, which is the ordinary shape: a
#: class the pinned tree has and this one has not. `FFT Options...` was filed behind
#: `java.awt.GridBagLayout`'s column-growth pass, which is neither a collaborator class, a
#: guard, a callee, an architecture, a widget nor a moment: every widget of that dialog is
#: transcribed and every answer it reads back is a `getNextBoolean` PyFiji has, and what was
#: said to be missing is the *layout* of a dialog with no labelled field in it. So the
#: residue was outside the tree a reader of `ij1/` would search — one directory over, in
#: `ij1/generic_dialog.arrange_grid`, whose own comment calls that growth *"the growth ij1
#: never needs"* and is falsified by that dialog.
#:
#: **Neither row is in the residue now and they left for different reasons**, which is worth
#: keeping beside the paragraph that counted them: #352 transcribed the Hartley transform and
#: `FFT` runs, and [#502](https://github.com/aseeber/PyFiji/issues/502) found that nothing in
#: `ij1/fft.py` had ever refused `FFT Options...` at all — `_refuse("options")` had no caller
#: and the layout it named is never asked on the arm the reference took, so the row ran the
#: moment the `MENU_GAPS` entry came out. Written in the past tense on purpose:
#: `tools/claim_audit.py` reads a present-tense *waits on* in this file as a live claim, and
#: it caught this very paragraph on #502's own branch.
#:
#: **`Image > Overlay > Add Selection...` reaches the same absence and is called built**
#: (`overlay_commands.py:467-470`, a `No Selection` dialog of one message and one checkbox
#: needing 279 px where its columns give 0). That row is #288's and #324 does not re-verdict
#: it, so this number falls by three and not by two — which is the honest reading and not a
#: rounding: the second row on that mechanism is a re-reading somebody else owns.
#:
#: **294 -> 290 with [#326](https://github.com/aseeber/PyFiji/issues/326)**, four of four, and
#: **no residue at all** — the second such class ticket by #303's own count, which claimed to be
#: the first. What makes it the cheaper of the two is that `ij.plugin.WindowOrganizer` is 189 lines with
#: no collaborator it does not already have: the arithmetic is its own, the window protocol
#: #295 built already carried nine of the twelve methods it needs, and the one thing it asks
#: for that PyFiji lacked — `nonImageList` — is a `Vector` and not a window class, so building
#: it costs nothing the thirteen rows waiting on *a non-image top-level window* are waiting for.
#:
#: **And the reference it owed was already committed**, which is the finding rather than the
#: count: `Cascade` and `Tile` are the specimen-dependent tier, and
#: `command-effects.tsv:415-416` plus `image_window.frame_size` close the arithmetic between
#: them with no launch. See `src/pyfiji/ij1/window_organizer.py`.
#:
#: **290 -> 286 with [#351](https://github.com/aseeber/PyFiji/issues/351)**, four of four and no
#: residue — the third ticket to leave none after #303 and #326, and the first of those three
#: that was a **submenu** ticket rather than a class one. It is also the first where *every* row
#: the ticket owned is a refusal in the reference. All four `Process ▸ Binary` EDM cells are
#: `THREW` at
#: `EDM.setup:131`'s 8-bit-binary guard on both specimens, so what the reference asserts is 8
#: lines of the class and the 280 under them are graded by the javadoc's own error bound
#: (`EDM.java:38-43`) against a brute-force exact distance map. That is the finding: a class
#: whose rows all refuse in the reference can still be answered by *building*, and the oracle
#: for the part nothing measured came out of the source rather than off a launch.
#:
#: **What made it four rather than one is #107.** `points`, `watershed` and `voronoi` are
#: `MaximumFinder` applied to the EDM, and #107 built that half — `isEDM` threaded through ten
#: methods whose only route in was `MaximumFinder.run`'s title test (`:226`), which reads the
#: literal `"EDM of "`: this class's own `TITLE_PREFIX[0]`, and a string nothing in PyFiji
#: wrote until now. This is the second entry here where the expensive half was already
#: committed (#326's was a reference, this one a transcription), and both were found by reading
#: the tree before the class.
#: **286 -> 285 with [#353](https://github.com/aseeber/PyFiji/issues/353)**, one of one and no
#: residue — a fourth ticket leaving none, and the smallest ticket on this list: one class, one
#: row, one submenu, one tier.
#:
#: The entry is worth its lines for what the row cost *outside* its class. `ij.plugin.Binner` is
#: forty lines of block arithmetic, and the six keys its cell moves are two dimensions, a stack
#: digest, an ROI, a threshold and a window frame — of which **three** are statements of
#: `ImagePlus.setProcessor2` that `image_plus.set_stack` had never carried
#: (`ImagePlus.java:792`, `:846`, `:879-880`). The third of them wanted `updateImage` on all
#: three implementations of #295's window protocol, including the stand-in inside
#: `command_survey.precondition`. So the smallest ticket on this list is the first whose class
#: was the cheap half, and the shape it adds is a row that is blocked by the *host* rather than
#: by a mechanism: nothing was missing from ij1's algorithm and three lines were missing from
#: the image.
#:
#: **The reference it owed was already committed**, a third time after #326 and #324:
#: `command-effects.tsv:224` carries a digest of every binned slice on both specimens, and
#: `image_window.frame_size` derives the frame the row re-packs to. No launch.
#: **285 -> 284 with [#321](https://github.com/aseeber/PyFiji/issues/321)**, one of **eight**
#: rows — and it is the entry that shows what this number is not. That ticket discharged all
#: eight rows of `Plugins ▸ Utilities` and seven of them stay right here, because a
#: `NeedsMechanism` row is still in the backlog by #147's rule: it turns green the day its
#: mechanism lands, and the mechanism queue is where it is counted.
#:
#: So this figure moved by one where the ticket moved eight, `BACKLOG_GROUPS` did not move at
#: all and neither did `TICKETS` — the group and the ticket both survive on their seven
#: remaining rows. **The destination oracle is the thing that saw this ticket land**
#: (`.claude/ralph/destination_check.py`), which is exactly what #321's own body warned:
#: *"Do not read the backlog count as the oracle — an honest transcription can leave it
#: unmoved."* Here it left it nearly unmoved.
#: **284 -> 283 with [#358](https://github.com/aseeber/PyFiji/issues/358)**, and it is the
#: narrowest entry in this list: one row, `Process ▸ Enhance Contrast...`, off a class ticket
#: that held exactly it. What is worth reading is not the -1 but the **two modules** it took
#: — `ij1/contrast_enhancer.py` for the class and `ij1/image_statistics.py` for the class it
#: reads seven fields off and computes none of. Five modules had named the second one as an
#: absence without any of them being able to build it, and all five had priced it from a
#: caller: the cost is in `getStatistics`' option word, and `MIN_MAX` is one bit of it.
#: `docs/wayfinder/contrast-enhancer-rows.md` §1. **Two modules per discharged row is the
#: widest ratio this list records** — every earlier entry is one module or none, and #308's
#: is one module for two rows.
#: **283 -> 269 with [#372](https://github.com/aseeber/PyFiji/issues/372)**, fourteen of
#: fourteen — which **ties** #307's fourteen as the largest single fall this number has
#: taken and does not beat it. The entry above #307's says *"the largest single fall"* and
#: it stays true; what separates the two at the same size is the residue. #307 left three
#: rows behind out of seventeen, and this leaves **none**: every one of
#: `ij.plugin.LutLoader`'s fourteen runs.
#:
#: Read it against #321's eight, too, which is the other big move nearby: seven of those
#: eight stayed right here on a mechanism, so that ticket moved this figure by one. Same
#: order of rows discharged, fourteen times the movement in this count — which is the
#: sentence #321's own body asked for (*"do not read the backlog count as the oracle"*)
#: seen from the end where the count happens to agree with the oracle.
#:
#: What made it available is that thirteen of the fourteen are *invariant* and their evidence
#: was already committed — `command-effects.tsv:248-261` is a sha256 over each palette's 768
#: bytes, so the arithmetic was graded before the module existed. `docs/wayfinder/
#: lut-loader-rows.md` §1. No launch, and no reference taken.
#:
#: **269 -> 262 with [#365](https://github.com/aseeber/PyFiji/issues/365)**: `ij.plugin.Converter`'s
#: seven remaining `Image ▸ Type` rows, and it is the same *shape* of move as #372's fourteen
#: with the evidence one column over. Five of the seven are `invariant` and their committed
#: evidence is the refusal itself — `command-effects.tsv:149` and `:151-154` are the
#: *Supported Conversions* dialog on both specimens, ten cells with one distinct value — so
#: those five were graded before a line was written, exactly as the palettes above were. The
#: other two are `specimen-dependent` and their evidence is the `img.px` digest in the same
#: table (`:147`, `:150`), which is why this ticket took no reference either.
#:
#: The reading worth carrying is that **a refusal can discharge a row**: `an unbuilt arm` is
#: not a synonym for *does not work*, and five rows left this count by doing what Fiji does,
#: which is to decline. `docs/wayfinder/converter-rows.md` §2 is the partition.
#:
#: **262 -> 260 with [#377](https://github.com/aseeber/PyFiji/issues/377)**: `ij.plugin.Resizer`'s
#: two rows, `Image ▸ Crop` and `Image ▸ Adjust ▸ Size...`, both `specimen-dependent` and both
#: discharged by running. Two is a small move and the entry is here for what it cost rather
#: than for its size: the two rows' committed cells (`command-effects.tsv:160` and `:213`)
#: record the **same** output digest on the same specimen, because both of them resize a
#: 16x16 selection to 16x16 and land in `ImageProcessor.resize`'s `roiWidth==dstWidth`
#: shortcut. So the pixel-level oracle this count moved on grades a crop twice and grades the
#: interpolation arithmetic — `DownsizeTable`, the bilinear gather, the averaging path —
#: **not at all**. `docs/wayfinder/resizer-rows.md` §4 is the reading that stands in for it,
#: and it is the honest form of #353's *"bought by reading"*: there, the digest graded the
#: whole computation; here it grades one arm of five.
#:
#: **260 -> 257 with [#331](https://github.com/aseeber/PyFiji/issues/331)**: seven rows
#: discharged and the count moves by **three**, which is the widest gap between those two
#: numbers any entry here has had. Four of the seven refuse on a mechanism and a
#: `NeedsMechanism` row stays in this count by design (#147's precedent) — so this is the
#: reading #321's body asked for, from the end where the count *disagrees* with the oracle:
#: `destination_check` reads seven discharged and this figure reads three, and both are right.
#:
#: `BACKLOG_GROUPS` does not move at all, and that is the same fact one level up:
#: `File > Import @ invariant` still keys a group, because `Results... ` and `Table... ` are
#: `ij.plugin.SimpleCommands`' rows in that submenu and refuse on a mechanism of their own. A
#: group empties when nothing in it is unbuilt *or* waiting, and this submenu is still
#: waiting. `docs/wayfinder/import-rows.md` §6.
#:
#: **257 -> 255 with [#388](https://github.com/aseeber/PyFiji/issues/388)**: three rows
#: discharged and the count moves by **two**, which is #331's gap again on a class a third its
#: size. `ij.plugin.StackEditor` backs `Add Slice`, `Delete Slice` and `Stack to Images`; the
#: first two ran and left, and the third stayed here by #147's precedent, waiting on a window
#: teardown [#501](https://github.com/aseeber/PyFiji/issues/501) has since built beside the
#: seventy lines above it. What was worth reading is *which* row stayed: the two that left are
#: stack edits — one slice in, one slice out, `setStack` either way — and the one that
#: remained is a **window-lifecycle** command wearing the same class, whose recorded cell
#: (`command-effects.tsv:183`) is `nimg=2>18` and `nwin=2>18` and barely touches the pixels.
#: So a class ticket's rows can sit on two sides of a mechanism boundary that has nothing to
#: do with the class, and the mechanism it sat on already had two rows behind it from
#: `ij1/commands.py` — `File ▸ Close` and `File ▸ Close All`, named by
#: [#305](https://github.com/aseeber/PyFiji/issues/305) without knowing this row would join
#: them. `docs/wayfinder/stack-editor-rows.md` §1.
#:
#: **255 -> 252 with [#335](https://github.com/aseeber/PyFiji/issues/335)**: six rows
#: discharged and the count moves by **three**, which is the widest gap between those two
#: numbers this constant has recorded. #331 discharged seven and moved four; #388 discharged
#: three and moved two; this one is half and half, and the half that stays is the half whose
#: mechanism a future ticket lands rather than this one.
#:
#: The three that leave are the three whose committed cell is an **error message**:
#: `Split Channels`, `Arrange Channels...` and `Stack to RGB` are each measured hitting a
#: type guard on both specimens, because neither of ADR 0014's two is multichannel or RGB.
#: The three that stay are two `PlugInDialog` windows (`Channels Tool...`,
#: `Color Picker...`, both on *a non-image top-level window*, which had sixteen rows before
#: them) and `Show LUT`, the only row in the whole backlog whose recorded observable is a
#: **pixel digest** — and the twenty-ninth mechanism name, `java.awt.Graphics2D's own
#: rasterisation`, is what it waits on. `docs/wayfinder/image-color-rows.md` §1.
#:
#: **252 -> 250 with [#370](https://github.com/aseeber/PyFiji/issues/370)**: two rows
#: discharged and the count moves by **two**, because neither of them refuses — the two
#: numbers a row ticket reports are equal here, where the three entries above it all have a
#: gap: #331 discharged seven and moved four, #388 three and two, #335 six and three.
#:
#: The two are `File ▸ New ▸ Hyperstack...` and `Image ▸ Hyperstacks ▸ New Hyperstack...`,
#: one class in two submenus, and what let them both run is that the arm their **cells**
#: record is the arm with the `Label images` checkbox clear: the committed `img.px` is
#: SHA-256 of 400·300·60 zero bytes and the committed `img.labels` is SHA-256 of `"|null"`
#: sixty times, both to the byte. The class's own default ticks that box, and that arm
#: refuses on `java.awt.Graphics2D's own rasterisation` — the same mechanism `Show LUT`
#: waits on, two paragraphs up, reached through `ImageProcessor.drawString` instead of
#: through a window. It costs this count nothing because it is not a row.
#: `docs/wayfinder/hyper-stack-maker-rows.md` §1.
#: **250 -> 250 with [#340](https://github.com/aseeber/PyFiji/issues/340)**: four rows
#: discharged and the count moves by **nothing**. Every earlier entry in this block records a
#: fall of at least one; this is the first that records none, and it is the honest end of the
#: sentence #321's body wrote and #331's entry above began — *do not read the backlog count as
#: the oracle*.
#:
#: All four of `Process ▸ Batch`'s rows refuse by a named mechanism, and a `NeedsMechanism`
#: row stays here by [#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent. So
#: `destination_check.py 340` reads four discharged and this figure reads zero, and both are
#: right: that reading subtracts the one bucket a ticket may honestly leave a row in and this
#: one does not. The gap of four **ties** #331's seven-and-three rather than beating it, which
#: is the same arithmetic #372's entry does against #307's fourteen.
#:
#: `BACKLOG_GROUPS` does not move either, for #331's reason one submenu over:
#: `Process > Batch @ invariant` still keys a group, because a group empties when nothing in
#: it is unbuilt *or* waiting and all four of these are waiting.
#:
#: What the four are waiting on is three different things, which is the ticket's finding and
#: not this constant's: `Measure...` stops at a `DirectoryChooser` its first statement opens,
#: `Convert...` at `GenericDialog.addPanel`, and `Macro... ` and `Virtual Stack...` — one
#: class — at the *one-argument* `GUI.newNonBlockingDialog`, which is not the overload
#: [#145](https://github.com/aseeber/PyFiji/issues/145) lifted three rows out of this count on.
#: `docs/wayfinder/batch-rows.md` §6.
#:
#: **250 -> 247 with [#314](https://github.com/aseeber/PyFiji/issues/314)**: four rows
#: discharged and the count moves by **three**, which is the entry above read in reverse.
#: #340 discharged four and moved none because all four refused; here one refuses and three
#: run, so three leave and one stays — and the pair, landing one after the other on two
#: submenus of four rows each, is as close as this block comes to a control for the sentence
#: it keeps repeating. Four discharged rows can move this number by nothing or by three, and
#: the difference is not a property of the ticket's size.
#:
#: The three that leave are `Scale... `, `Specify...` and `Straighten...` — three ij1 classes
#: with nothing in common — and the one that stays is `Enlarge...`, waiting on the
#: thirty-second mechanism name, `GenericDialog.addToSameRow`. It is the third **layout**
#: entry in that vocabulary after the column-growth pass and the third button, and the first
#: of the three whose site is a real ij1 method rather than a stand-in.
#:
#: `BACKLOG_GROUPS` does **not** move, for #340's reason exactly even though the split of
#: rows is the opposite: a group empties when nothing in it is unbuilt *or* waiting, and
#: `Edit > Selection @ invariant` still has `Enlarge...` waiting in it. So the group survives
#: on one row where #340's survived on four. `docs/wayfinder/selection-rows.md` §1.
#:
#: **247 -> 245 with [#391](https://github.com/aseeber/PyFiji/issues/391)**: two rows
#: discharged and the count moves by **two**, because this ticket refuses nothing. That is
#: #377's and #370's shape rather than #331's, #335's, #340's or #314's, where three, three,
#: nought and three moved against seven, six, four and four discharged. The sentence this
#: block keeps repeating — *do not read the backlog count as the oracle* — is unaffected by a
#: case where the two figures happen to agree, which is the point of writing the entry rather
#: than omitting it.
#:
#: `BACKLOG_GROUPS` does **not** move, and here for neither #340's reason nor #314's: both of
#: this class's groups are left with rows that are plainly `NotBuilt` rather than waiting.
#: `Image > Transform @ specimen-dependent` keeps seven rows over four classes
#: (`filter.Transformer`'s four, `Rotator`, `Translator`, and `SimpleCommands`' one waiting
#: row) and `Image > Stacks > Tools  @ specimen-dependent` keeps four over four
#: (`StackCombiner`, `GroupedZProjector`, `StackPlotter`, `StackReducer`). A spanning class
#: leaving two groups without emptying either is `resizer`'s and `hyper_stack_maker`'s shape;
#: what is new is that neither group survives on a `NeedsMechanism` row.
#: `docs/wayfinder/stack-reverser-rows.md` §1.
#:
#: **245 -> 242 with [#316](https://github.com/aseeber/PyFiji/issues/316)**, and it is a
#: three-row fall from a four-row ticket: `Canvas Size...`, `Color Threshold...` and
#: `Coordinates...` leave the backlog and `Line Width... ` stays in it as a
#: `NeedsMechanism`. So `BACKLOG_GROUPS` does not move and neither does `TICKETS` — the
#: `Image > Adjust @ invariant` group survives on three refusing rows, which is the first
#: entry here where a ticket discharges **every** row it owns and its own group outlives
#: it. `docs/wayfinder/adjust-rows.md`.
#:
#: **242 -> 241 with [#317](https://github.com/aseeber/PyFiji/issues/317)**, a one-row fall
#: from a three-row ticket, and it is the smallest ratio any submenu term here has posted:
#: `Hyperstack to Stack` leaves the backlog and the other two stay in it as `NeedsMechanism`
#: rows, which is #147's precedent and the reason the backlog and the destination disagree by
#: two on this ticket. The group `Image > Hyperstacks @ invariant` survives on those two, so
#: `BACKLOG_GROUPS` does not move — the same shape as #316's entry above, one row shallower.
#: `docs/wayfinder/hyperstack-rows.md`.
#:
#: **241 -> 239 with [#393](https://github.com/aseeber/PyFiji/issues/393)**, a two-row fall
#: from a two-row ticket, and the **largest ratio** any entry here has posted since #391's —
#: for the same reason, because it is the same shape. `ij.plugin.SubstackMaker` answers
#: `Image > Stacks > Tools  > Make Substack...` and `Image > Hyperstacks > Make Subset...` at
#: one argument, so one module discharges two rows and neither is a `NeedsMechanism`.
#: `BACKLOG_GROUPS` does not move: both groups still hold plainly unbuilt rows of other
#: classes. `docs/wayfinder/substack-maker-rows.md`.
#:
#: **239 -> 238 with [#320](https://github.com/aseeber/PyFiji/issues/320)**, a one-row fall
#: from a three-row ticket — #317's ratio exactly, and for #317's reason: `Install...` leaves
#: the backlog and `Run...` and `Record...` stay in it as `NeedsMechanism` rows. So the
#: backlog and the destination disagree by two on this ticket, which is #147's precedent for
#: the third time.
#:
#: `BACKLOG_GROUPS` does not move and neither does `TICKETS`: the group
#: `Plugins > Macros @ invariant` survives on those two refusing rows, which is #316's shape
#: and #317's. **What is new is that the row leaving is the one whose module the backlog had
#: already been told about** — `ij1/macro_installer.py` transcribed `install` for #65 and
#: registered no label, so this is the first fall here produced by a *declaration* added to a
#: file the tree already had rather than by a file the ticket wrote.
#: `docs/wayfinder/macros-rows.md`.
#:
#: **238 -> 237 with [#406](https://github.com/aseeber/PyFiji/issues/406)**, a one-row fall
#: from a ticket that owns **no rows at all**, and that is the first of its kind in this block.
#: Every entry above is a submenu or a class ticket: it names a set of rows, builds some of
#: them and leaves the rest. #406 is a *mechanism* ticket — its unit is
#: `ij.plugin.frame.PlugInFrame`, which backs no menu row anywhere — and the row that leaves
#: the backlog is one it inherited from #316. So the sentence this block keeps repeating gets
#: its sharpest case yet: **the backlog count is not this ticket's oracle and could not be.**
#: A mechanism ticket that freed nothing would look identical here to one that was never
#: raised, and what says #406 landed is `command_survey --pane mechanism` — where
#: `a non-image top-level window` falls 25 -> 24 — plus the cell asserted in
#: `tests/test_adjust_rows.py`.
#:
#: `BACKLOG_GROUPS` does **not** move, for #316's own reason read the other way round: that
#: entry recorded `Image > Adjust @ invariant` surviving on three refusing rows when its
#: ticket discharged every row it owned, and this one takes the third of those three away and
#: leaves two. A group that outlived the ticket that owned it now outlives the ticket that
#: paid its mechanism as well. `docs/wayfinder/non-image-windows.md` §1.
#:
#: **237 → 228 with [#412](https://github.com/aseeber/PyFiji/issues/412), the largest single
#: fall this constant has recorded**, and the one whose *reason* is furthest from the number.
#: Nine rows leave together because `ij.plugin.filter.Binary` backs all nine, and the
#: evidence behind eight of them is a guard: `command-effects.tsv:284-291` has them `THREW`
#: on both specimens, in two different places — the 16-bit arm at
#: `PlugInFilterRunner`'s `DOES_8G|DOES_8C` check, the 8-bit arm at `showDialog:82`'s
#: `isBinary()`. So the fall of nine measures the class's reach and not the work's depth: the
#: reference could not have graded the morphology however much of it had been written, and
#: what actually grades it is `tests/test_binary_rows.py`'s second implementation of
#: `ByteProcessor.filter`. `docs/wayfinder/binary-rows.md` §1 and §6.
#:
#: **228 → 225 with [#352](https://github.com/aseeber/PyFiji/issues/352), and the third of
#: the three was not that ticket's row.** `FD Math...` and `Custom Filter...` are the ticket;
#: `Process ▸ FFT ▸ FFT` had been sitting in `NeedsMechanism` since
#: [#324](https://github.com/aseeber/PyFiji/issues/324), and the mechanism it named is the one
#: the other two forced — `ij1/fht.py`, which now transcribes it. So this fall is the first here to mix the two kinds of
#: discharge in one commit — two rows a ticket owed and one the mechanism queue did — and it
#: is the only shape in which `BACKLOG_ROWS` and the undischarged count fall by different
#: amounts. `docs/wayfinder/fft-invariant-rows.md` §6.
#:
#: **225 → 224 with [#336](https://github.com/aseeber/PyFiji/issues/336), which answered two
#: rows and moved this by one.** `Montage to Stack...` runs and leaves the backlog;
#: `Insert...` is `NeedsMechanism` and stays in it, because a row waiting on a mechanism is
#: still somebody's to build — the mechanism queue's, not the row ticket's. That is the
#: ordinary case rather than a new one (#333's two rows moved this by zero), and it is worth
#: a line here only because the pair is *split*: one ticket, one submenu, two rows, one fall.
#:
#: **224 → 223 with [#337](https://github.com/aseeber/PyFiji/issues/337)**, one row answered
#: and one fall, which is the plainest shape this pin has and is worth a line for the
#: comparison it completes. The three entries above it are a nine-row class ticket, a
#: three-row mixed discharge and a split pair; this is a submenu x tier ticket of **one** row,
#: the unit's smallest legal size, and the pin moves by exactly the ticket's own rows. That
#: `Image > Stacks @ invariant` empties is why `TICKETS` falls with it below — a fact the
#: nine-row entry above could not show, because its class ticket was retired by its rows and
#: not by its submenu.
#:
#: **223 → 214 with [#433](https://github.com/aseeber/PyFiji/issues/433): nine rows owed,
#: nine answered, nine off — which ties #412's fall and is the largest this pin takes.**
#: `ij.plugin.filter.Shadows` is the same nine-row class shape as #412's `Binary`, so the
#: fall is the same size; what separates them is where the work went. #412's nine rows were
#: nine guards and nine measured refusals. These nine are eight two-statement methods and a
#: twenty-turn loop, and every one of them bottoms out in **one** call the port did not
#: have — `ImageProcessor.convolve3x3`, whose four overrides round, clamp and choose their
#: pixels differently enough that `shadows-reference.tsv` needed five kernels no menu row
#: carries to reach the arithmetic at all. So the pin falls by nine and the transcription is
#: four processors, which is the widest this ratio has been.
#:
#: **214 → 208 with [#427](https://github.com/aseeber/PyFiji/issues/427): six rows owed, six
#: answered, six off — and it is the first fall here whose rows are in *three* submenus.**
#: Every entry above it is a submenu or a class whose rows sit in one; `ij.plugin.filter
#: .Filters` puts one row in `Edit`, three in `Process` and two in `Process ▸ Noise`, which
#: is #142's spanning clause earning a ticket. What it cost is the second half of the
#: entry above: `Shadows` bought `convolve3x3` and these six bought `filter(int)`, the other
#: 3x3 door — and the two doors disagree about the border of the same image, which is why
#: `Smooth` and `Sharpen` leave different edges on an RGB plane.
#: 208 -> 203 with [#426](https://github.com/aseeber/PyFiji/issues/426), which is
#: `ij.plugin.filter.Filler`'s five: four in `Edit` and one in `Analyze`. The **second**
#: spanning entry in a row, after `Filters`' six across three submenus, and it spans for a
#: different reason: `Filters` is one class whose arguments happen to be filed under three
#: menus, and this one is a class ij1's own javadoc describes as *"Fill, Clear, Clear Outside
#: and Draw"* — four rows — with `Label` bolted on as a fifth that shares nothing with them
#: but the file.
#:
#: What it cost is the drawing: `lineTo`, `drawDot`, `drawRect`, `drawPolygon`, `fillOutside`
#: and `Roi.drawPixels` across five selection families. `BACKLOG_GROUPS` does not move —
#: `Edit` and `Analyze` both still hold plainly unbuilt rows of other classes.
#:
#: **203 -> 202 with [#432](https://github.com/aseeber/PyFiji/issues/432)**, one row, and the
#: smallest fall this pin can take. It is worth an entry for the ratio rather than the
#: number: the two entries above took five and six rows for one class each, and this one
#: takes **one row for 185 measured reference rows** — because `ij.plugin.filter.SaltAndPepper`
#: is forty-four lines whose answer is a draw from a generator nothing can seed, so the
#: evidence is not *what the pixels became* but *which stream produced them*. A backlog count
#: is a count of rows and says nothing about that, which is the general form and the reason
#: this pin has never been the ticket's oracle.
#:
#: **201 -> 200 with [#392](https://github.com/aseeber/PyFiji/issues/392)**, one row again,
#: and the ratio goes the other way from the entry above: 2,570 measured reference cells for
#: one row, and **none of the algorithm behind it was written by that ticket**.
#: `ij.process.StackStatistics` arrived with #358 for a different row's checkbox. What #392
#: bought with 2,570 cells was the right to narrow one guard — from the `LIMIT` bit to ij1's
#: `limitToThreshold && ip.isThreshold()` — and a backlog count cannot see the difference
#: between a ticket that wrote 360 lines and one that changed an `and`. That is the general
#: form and the reason this pin has never been a ticket's oracle.
#:
#: **200 -> 199 with [#366](https://github.com/aseeber/PyFiji/issues/366)**, one row again,
#: and the ratio is a third shape: 1,455 measured reference cells for one row, of which 530
#: are two methods of a class that is **not the one the ticket is named after**.
#: `ij.plugin.GaussianBlur3D`'s z pass goes through `ImageStack.getVoxels` and `setVoxels`,
#: and this port had neither; a backlog count sees one row move and cannot see that what
#: moved it was an `ImageStack` gap. Three consecutive entries, three different relations
#: between a row and what it cost, and the pin has told a reader nothing about any of them.
#:
#: **199 -> 198 with [#411](https://github.com/aseeber/PyFiji/issues/411)**, one row again,
#: and a fourth relation: 3,087 measured reference cells for one row, of which 54 are for a
#: class in **`java.awt`**. `ij.plugin.filter.BackgroundSubtracter`'s default RGB arm goes
#: through `ColorProcessor.getHSB`/`setHSB`, which are a loop around
#: `java.awt.Color.RGBtoHSB`/`HSBtoRGB` -- and this JRE ships no `src.zip`, so the only
#: citation those two can have is a measurement. A backlog count sees one row move and
#: cannot see that the ticket's hardest evidence problem was a class ij1 did not write.
#:
#: **198 -> 194 with [#446](https://github.com/aseeber/PyFiji/issues/446)**, and it is the
#: **largest single drop since this pin was written down** — four rows at once, from a class
#: of ninety-two lines with no dialog, against the five consecutive entries above it that
#: each moved one. Which is the sharpest reading this pin has ever offered and it is still
#: not about effort: `ij.plugin.filter.Transformer` cost two `ImageProcessor` doors and three
#: `StackProcessor` methods, where #411 cost one row and a class in `java.awt`. Six entries,
#: six different relations between a row and what it cost, and the count has told a reader
#: nothing about any of them. **Read the ratio and never the pin**: 738 measured cells for
#: four rows here, against 3,087 for one there.
#:
#: **194 -> 193 with [#448](https://github.com/aseeber/PyFiji/issues/448)**, one row, and a
#: seventh relation — the cheapest yet by every measure this comment has tried. 126 reference
#: rows, a ninety-nine-line class, and not one line of new arithmetic: `UnsharpMask` is one
#: affine combination over `GaussianBlur`, which the tree has had since #87. Set it beside
#: the entry two up, `Subtract Background...`, whose row is in the **same submenu** and cost
#: 3,087 cells and 1,441 lines — and the difference is one bit of the flag word, because
#: `CONVERT_TO_FLOAT` means this class never sees a `ColorProcessor` and that one does.
#:
#: So the pin's whole history now includes two adjacent rows two orders of magnitude apart
#: in cost, which is the strongest version of what it has been saying all along. What #448
#: actually bought is also not in this number at all: it is a line in
#: `plugin_filter_runner`, which was taking the `CONVERT_TO_FLOAT` snapshot and handing the
#: filter `None`.
#:
#: **193 -> 192 with [#330](https://github.com/aseeber/PyFiji/issues/330)**, one row, and an
#: eighth relation the pin cannot show: the row cost **nothing that was not already here**.
#: `ij.plugin.frame.PasteController` is 85 lines over a frame #406 built, a `Blitter` table
#: #86 transcribed and a `Roi` static that took three functions to add — so the count moves
#: by the same 1 as #448's ninety-nine-line class and #411's 3,087-cell one, and what this
#: entry is actually about is a class census two instruments disagree on. Nine rows of the
#: team's menu are backed by an ij1 `PlugInFrame` subclass; the refusal queue sees six,
#: because a sentence only exists where a module wrote one, and this row had no module.
#: `tests/test_paste_controller.py` §6 is that derivation. **Read the ratio and never the
#: pin** holds for an eighth entry, and the ratio here is the smallest it has been.
#:
#: **192 -> 191 with [#428](https://github.com/aseeber/PyFiji/issues/428)**, one row, and a
#: ninth relation: the row that left this backlog is the first to leave it **carrying a raise**.
#: `ij1/fractal_box_counter.py` transcribes `ij.plugin.filter.FractalBoxCounter` end to end
#: except for `plot:216-220`, which is `ij.gui.Plot` and refuses — and the row is still `runs`
#: rather than `an unbuilt arm`, because `executer.is_built` asks the class and the label and
#: the raise is four methods down. What makes that honest rather than a loophole is the measured
#: cell: `command-effects.tsv:367` is `THREW` on both specimens and **neither reaches the
#: refusal**, so a `MENU_GAPS` entry would have refused at the door and made both cells
#: unreachable. **Read the ratio and never the pin** holds for a ninth entry, and the ratio here
#: is one row for 240 lines of transcription, 337 measured reference rows and a fitter.
#:
#: **191 -> 190 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, one row, and a
#: tenth relation: the row left this backlog against a class the tree had **already had a third
#: of for six landings**. `ij1/fft_filter.py` arrived with #352 holding `tileMirror` alone, with
#: no `MENU_ROWS` and no `MENU_GAPS` — so `executer._register_module` read it as registering
#: nothing and the count stayed exactly where it was while the file grew. A backlog pin cannot
#: see a partial class at all; it sees 1 either side of the moment the seventh method lands.
#:
#: And what the ticket actually bought is again not in this number: 208 `filter` rows of
#: measured evidence for `ij.process.FHT`, which has been transcribed since #352 and compared
#: against ij1 never — #352's own row is `THREW` eleven statements above its first transform.
#: Two defects fell out of putting pixels through it, and neither is in this class:
#: `float_processor.find_min_and_max` kept the wrong signed zero, and
#: `ImagePlus.reset_min_and_max` was not clearing the threshold its three ij1 overrides clear.
#: **Read the ratio and never the pin** holds for a tenth entry: one row for 293 reference rows,
#: 1,391 compared cells and two fixes in modules the ticket was not about.
#: **190 → 189 with [#368](https://github.com/aseeber/PyFiji/issues/368)**, and the ratio this
#: comment keeps asking to be read is at its widest yet: **one** row out of the backlog for
#: `ZProjector.doHyperStackProjection`, 48 lines that had been a named absence since #39 and
#: that the row which named it could not reach. The row bought is in `Image ▸ Stacks ▸ Tools `;
#: the arm it built belongs to a row in `Image ▸ Stacks`, which was already built and was
#: refusing on every hyperstack. A backlog count sees the first and not the second.
#: **189 → 188 with [#374](https://github.com/aseeber/PyFiji/issues/374)**, and the ratio is
#: the same shape one class over: **one** row out of the backlog, and the thing bought is
#: `ChannelSplitter.split`'s hyperstack arm — which had been refusing since #55 for a call ij1
#: makes only under `:88`'s `isComposite() && getMode()==GRAYSCALE`. The refusal was *wider
#: than the absence*, and no row of `Image ▸ Color` could see that, because `Split Channels`'
#: own measured cell is the type error at `:30-31`. `MontageMaker.makeHyperstackMontage:250` is
#: the caller that walked into it, one submenu away, and the reason it could be fixed rather
#: than merely noticed is that `docs/wayfinder/montage-reference.tsv`'s `hyper` group is the
#: **first committed cell in the tree that reaches `split` at all** — which is exactly the
#: thing `channel_splitter.SPLIT_GREYS_ABSENT` said was missing when #317 left the arm alone.
#: **188 → 187 with [#386](https://github.com/aseeber/PyFiji/issues/386)**, one row, and the
#: ratio is the inverse of the two entries above: **nothing** of anybody else's absence was
#: bought, because `ij.plugin.Slicer` reached no refusal to narrow. What it wanted from
#: `image_processor` did not exist at all — `getInterpolatedPixel`, `getInterpolatedValue` and
#: `getInterpolatedRGBPixel` had never been given a public door, only the private array gather
#: `resize` and `rotate` share — so the landing adds three functions where #368 built an arm
#: and #374 repaired a guard. One row out of the backlog and no row anywhere else moved.
#: **187 → 186 with [#376](https://github.com/aseeber/PyFiji/issues/376)**, one row, and the
#: same ratio again for the opposite reason: `ij.plugin.Projector` needed seven modules that
#: were already built — `Duplicator`, `Concatenator`, `ChannelSplitter`, `RGBStackMerge`,
#: `NewImage`, `CompositeImage` and `ImageProcessor.resize` — and found nothing in any of them
#: to narrow or repair. #386 added three functions because what it wanted did not exist; this
#: one added none, because everything it wanted did.
#: **186 → 185 with [#387](https://github.com/aseeber/PyFiji/issues/387)**, one row, and it is
#: the entry above's ratio a second time with one thing added rather than none — but the thing
#: is a *predicate nobody else can call*. `LUT.LutsDiffer` (`LUT.java:112-136`) is four lines
#: whose only caller in the whole 1.54p tree is `StackCombiner.run:30`, so it arrived with this
#: row and can be reached by no other. Set beside #386's three interpolation functions, which
#: `resize` and `rotate` had wanted privately for years, the pair brackets what "the landing
#: added something" can mean: a gather several rows will use, and a predicate exactly one row
#: ever will. Neither is an absence anybody else was waiting on, which is why this figure moves
#: by one in both cases and no other row's bucket moves at all.
#: **185 → 184 with [#429](https://github.com/aseeber/PyFiji/issues/429)**, one row, and the
#: ratio is a third shape beside #386's three-functions and #376's none: the landing added
#: **two** functions nobody else can call and one nobody else will. `Tools.rank(double[])`
#: and `ij.util.FloatArray` had no port and were hosted at their one reader rather than given
#: a `tools.py` (`file_saver.py:117`'s rule), and `Extrapolator` is `LineGraphAnalyzer`'s own
#: inner class. So nothing of anybody else's absence was bought and nothing of anybody else's
#: was needed — the row was held up by a class it does not reach until `:164`.
#: **184 → 183 with [#390](https://github.com/aseeber/PyFiji/issues/390)**, one row, and the
#: ratio is a **fourth** shape: the landing added nothing and *moved* something. #386's three
#: interpolation functions were a gather several rows will use, #387's `LUT.LutsDiffer` a
#: predicate exactly one row can call, #429's two a utility that had never been a class here,
#: and #376's none at all because everything it wanted existed. `ij.plugin.StackReducer` is
#: #376's case with one exception: it wanted `image_stack.stack_of`, `set_stack`,
#: `set_stack_dimensions`, `Stack.add_slice_processor`, `GenericDialog` and
#: `IJ.show_progress_index`, every one already built, and the one thing it needed twice was a
#: JLS §5.1.3 `(int)` cast that existed **three times already** under three private names.
#: So `image_plus.java_int_cast` is `xy_coordinates.java_int_cast`'s body relocated rather
#: than a fourth copy, and the figure this entry is really about is the one it did not move:
#: `MODULES` went 234 → 235 and `REFUSING_DEFS` stayed at 282.
#: **183 → 182 with [#357](https://github.com/aseeber/PyFiji/issues/357)**, one row, and the
#: ratio is a **fifth** shape: the landing added nothing, moved nothing, and *un-ruled*
#: something. The four above are a gather several rows will use, a predicate exactly one row
#: can call, a utility that had never been a class here, and a relocation. This one wanted
#: `composite_image.wrap`, `set_mode`, `reset_display_ranges`, `GenericDialog.add_choice` and
#: `IJ.error`, every one already built — #376's case — with one exception that is not a new
#: function but a **retracted ruling**: `wrap`'s docstring had `CompositeImage.java:62-63`
#: down as an arm with no case, *"and inventing `dimensionsSet` to express one would be
#: inventing the field the ADR removed"*. `IJ.macroRunning()` hands that constructor a
#: single-channel stack and the arm fires, so the field is now
#: `image_plus.ImagePlus.dimensions_set`, one writer and one reader.
#:
#: The figure this entry is really about is again one it did not move: `MODULES`,
#: `REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` all hold, the first because the class went into
#: a module #90 had already put here and the second because a new refusal and a retired one
#: cancelled. `tools/port_barrier.py`'s pin block is where that arithmetic is written out.
#: **182 -> 178 with [#482](https://github.com/aseeber/PyFiji/issues/482)**, four rows, and
#: it is the largest single fall this pin has recorded. Every entry above moves it by one,
#: because a row ticket builds a row; this one built a **mechanism** — `ij.io.SaveDialog`,
#: eighteen labels — and four of the eighteen ran on the same commit. The other fourteen
#: stayed in the backlog: ten moved to encoder names, three to mechanisms the queue already
#: had, and one became `an unbuilt arm`, which is inside `BACKLOG` too.
#:
#: So the ratio this block has been tracking reads a sixth shape: a landing that moved
#: eighteen rows and discharged four. `port_barrier` is the figure that makes the
#: difference visible from the other side — 288 -> 286 refusing defs while `MODULES` went
#: 242 -> 244, the first commit here to add modules and subtract refusals at once.
#: **178 -> 177 with [#483](https://github.com/aseeber/PyFiji/issues/483)**, one row —
#: `Plugins ▸ Shortcuts ▸ List Shortcuts` — and it is the first entry here whose row was
#: **already declared** when the landing began. #338 took it off `NotBuilt` and put it on
#: `NeedsMechanism`, where it sat in this count; #483 built the mechanism and it left. So the
#: backlog's arithmetic and the expression above disagree about what a mechanism ticket does,
#: and both are right: the expression counts declarations and this counts rows that do not
#: work. A row moves this number twice in its life and that one once.
#: **177 → 176 with [#378](https://github.com/aseeber/PyFiji/issues/378)**, one row, and a
#: **seventh** shape for the ratio this block tracks: `ij.plugin.ScaleBar` needed five
#: mechanisms that did not exist and not one of them was a refusal anybody had narrowed.
#: `ImageProcessor.getStringWidth` and the glyph-ink table under it,
#: `GenericDialog.addCheckboxGroup`, `GenericDialog.enableYesNoCancel`, `GridLayout` inside
#: `arrange_grid` and `ImageProcessor.reset` — so #386 added three functions to an existing
#: module, #376 added none because everything it wanted existed, and this one adds a
#: **shipped asset**, `src/pyfiji/ij1/glyph_ink.txt`.
#:
#: **And it is the first entry here whose landing paid a mechanism five other rows were
#: filed under, and still moved this figure by exactly one.** Four of the five went sideways
#: onto `GridBagLayout's column-growth pass` and the fifth, `Calibration Bar...`, moved down
#: its own class to `ImagePlus.flatten` — all five are still in the backlog, so a landing that
#: retired two names from `MECHANISM_NAMES` discharged nothing but its own row. #482's entry
#: above is the counter-case and the pair is the reading: there, paying `ij.io.SaveDialog`
#: moved eighteen rows and discharged four. What separates them is not the size of the
#: mechanism but whether the rows behind it were waiting on *only* that — and nothing short
#: of building it can tell you which kind you have.
#: **176 → 175 with [#371](https://github.com/aseeber/PyFiji/issues/371)**, one row, and it is
#: the first entry here to record a landing that moved this figure while the one before it
#: moved nothing. [#407](https://github.com/aseeber/PyFiji/issues/407) built
#: `ij.plugin.SurfacePlotter` end to end and left this number where it found it, because that
#: row's answer is `NeedsMechanism` and `BACKLOG` holds those; `ij.plugin.LUT_Editor`'s answer
#: is **runs**, so it leaves. Two consecutive one-row tickets, the same amount of work, and
#: one digit between them — which is the clearest statement this pin can make that it counts
#: *rows that do not work* and says nothing about what a ticket cost.
#:
#: The ratio this block tracks reads an eighth shape, and it is the plainest: `Edit LUT...`
#: needed **no** mechanism that did not exist. Every absence `ij1/lut_editor.py` names —
#: `GenericDialog.addPanel`, `ij.gui.ColorChooser`, the Graphics2D grid, the modal message box
#: — is behind the dialog, and the arm `command-effects.tsv:175` recorded never opens it. The
#: two modules the landing adds are the row's own class and `ij.measure.SplineFitter`, a
#: collaborator with no menu row at all.
#:
#: **175 → 174 with [#493](https://github.com/aseeber/PyFiji/issues/493)**, one row
#: (`Plugins ▸ Shortcuts ▸ List Commands`), and the ratio reads a **ninth** shape that is the
#: sharpest one yet for what this pin does and does not say. That ticket built
#: `ResultsTable.show` end to end — both arms, plus four `IJ` accessors, three repaints and a
#: `clone` — and paid a mechanism **seven** rows were filed under. One row left. The other six
#: turned out to be waiting on six different things that the one name had been standing in
#: front of, four of which had to be declared, so the *vocabulary* moved 44 → 48 on the same
#: commit this figure moved by one.
#:
#: That is the first landing where this pin and `MECHANISM_NAMES` moved in opposite directions
#: at different magnitudes, and it is why the block above insists the ratio is not a
#: productivity measure: a ticket can pay a large mechanism and free one row, because what a
#: mechanism's label count measures is how many sentences named it and not how many rows it was
#: the last thing standing in front of.
#: **174 -> 167 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, seven rows, the
#: largest single fall this figure has had, and a **tenth** shape for the ratio block above.
#: `ij.plugin.frame.Editor` is the third of the seven window classes under
#: `a non-image top-level window` and had ten of the entry's labels; seven of the ten are rows
#: and all seven run.
#:
#: Read against the #493 entry directly above, the pair is the cleanest illustration this pin
#: has of what it does not measure. That ticket paid a mechanism seven rows were filed under
#: and freed **one**, growing the vocabulary by four. This one paid a mechanism ten *labels*
#: were filed under, freed **seven**, and moved the vocabulary by **none**. Same queue, same
#: unit, opposite arithmetic in both columns — because what decides the fall is neither the
#: mechanism's size nor the class's, it is how many of the sentences naming it named nothing
#: else. Here nine of ten did.
#:
#: The three that did not leave are three different things: `Text...` names a second class,
#: `Interactive Interpreter...` names a second mechanism, and `Startup Macros...` named the
#: wrong window and is re-filed. None of the three is a row that stopped being in the backlog,
#: which is why this figure falls by seven where the mechanism entry falls by eight.
#: **167 -> 161 with [#494](https://github.com/aseeber/PyFiji/issues/494)**, six rows, and an
#: **eleventh** shape for the ratio block above: a fall of six against a vocabulary that falls
#: by **five**. Every entry above this one moves the two columns the same way or leaves one
#: still; this is the first where both fall, and the gap between six and five is the one
#: many-to-one the encoder table ever had — `Raw Data...` and `LUT...` shared
#: `ij.io.ImageWriter`, so one name leaving freed two rows.
#:
#: Read against the two entries directly above, the three together are the whole range the
#: ratio can take and they landed in three consecutive tickets: #493 paid a seven-row
#: mechanism, freed one and **grew** the vocabulary by four; #495 paid a ten-label one, freed
#: seven and moved it by **none**; this one pays five names, frees six and **shrinks** it by
#: five. So a reader of this pin now has an instance of each direction, and the block above's
#: insistence that the ratio is not a productivity measure has three specimens rather than an
#: argument.
#:
#: What is different here is *why* the vocabulary shrinks, and it is the one reading in this
#: block that is about a sentence rather than about a row: `ij.io.ImageWriter` was transcribed
#: whole before either of its two labels was filed under it, so one of the five names this
#: landing retires had never been a gap at all. `docs/wayfinder/plain-writers-rows.md` §2 is
#: that argument and names the check nothing in the tree runs.
#:
#: **161 -> 160 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, one row, and the
#: vocabulary unmoved at 43 — a **twelfth** shape, and the plainest one the ratio block has:
#: a window class landed, one of the six labels naming it came back, and no sentence was
#: declared or retired. It is #406's arithmetic repeated on the sibling class:
#: `ij.plugin.frame.PlugInFrame` had six labels and freed **one**
#: (`Image ▸ Adjust ▸ Line Width... `), and `ij.plugin.frame.PlugInDialog` has six and frees
#: **one** (`Image ▸ Color ▸ Color Picker...`). Two of the seven window classes, the same
#: group size, the same fall, and the two files are 59 and 61 lines of Java.
#:
#: That is the third specimen of #483's corrected rule and the first where the rule's own
#: prediction is **wrong in the ticket's favour**. The rule is *a group's size is an upper
#: bound and the fall is the number of its sentences that name the class and nothing else*,
#: and by it this fall should have been **zero**: all six sentences enumerate what hangs in
#: the window as well as the window. What the rule cannot see is that the enumerations are
#: not comparable — `ColorPicker`'s is a 110x322 picture drawn with `ImageProcessor` calls
#: this port has, and `ContrastAdjuster`'s is four `java.awt.Scrollbar`s, a plot canvas and a
#: worker thread it has not. So a sentence naming a second thing tells you the row has a
#: **price** and not that it is impossible, and `docs/wayfinder/plug-in-dialog.md` §1 is
#: where that correction is written up.#: **160 -> 156 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, four rows, and
#: a **thirteenth** shape for the ratio block above -- the only one so far where the
#: vocabulary moves and **nothing is built**. `GridBagLayout's column-growth pass` is
#: retired and `Toolbar.repaintTool` declared, so `MECHANISM_NAMES` holds at 43 with both
#: terms moving, while this figure falls by four.
#:
#: Six labels left the mechanism queue and four of them are rows that run: `FFT Options...`,
#: `Reduce Dimensionality...`, `Page Setup...` and `Plots...`. The other two --
#: `Set Measurements...` and `Analyze Particles...` -- left the queue for `an unbuilt arm`,
#: which is still `command_survey.BACKLOG`, so they do not move this pin at all. That is the
#: distinction the ninety-fourth caution draws, arriving twice in one landing: a refused row
#: stays in the backlog however its refusal is spelled.
#:
#: What the measurement was: `GenericDialog.showDialog` returns at `:1509-1512` before
#: `pack()`, so under the options string `tools/command_effects.js` drives every row with,
#: ij1 lays out **none** of the seven dialogs that entry named. Two of the four landings
#: needed no new code at all; two needed the tail of a method whose author had stopped
#: writing in front of a wall that was not there. `docs/wayfinder/column-growth-rows.md`.
#:
#: **156 -> 152 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, four rows, and all four
#: are rows that now *run*: `Home`, `Image` and `temp` under `File > Show Folder` and
#: `File > Save As > Image Sequence... `. The ten `IJ.getDirectory` arms that gated
#: them were one dict and one `raise`, so this is the plainest shape this constant
#: records — nothing re-filed into the backlog and nothing left it any other way.
#:
#: **152 -> 149 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, three rows and
#: the vocabulary reading **43 on both sides** — the fourth direction the ratio above can take
#: and the one the three consecutive specimens left out. #493 grew it by four, #495 moved it by
#: none with nothing arriving, #494 shrank it by five; this one holds it still by *exchange*,
#: `ij.gui.ImageWindow.close` out and `ij.gui.ImageWindow's replacing constructor` in. Unmoved
#: because nothing happened and unmoved because two things did are the same number, and only
#: this entry can tell a reader they are two events.
#:
#: The three rows are `File ▸ Close`, `File ▸ Close All` and `Image ▸ Stacks ▸ Stack to
#: Images`, and the fourth label behind that mechanism — `Stack to Hyperstack...` — stays, so
#: the fall is three where the mechanism entry held four. What is different here is *why* the
#: fourth stays: it was never waiting on the method, it was waiting on a different member of
#: the same class, and no instrument could say so until the method was built.
#: `docs/wayfinder/image-window-close-rows.md` §1 is the argument.
#:
#: **149 -> 148 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, one row, and the
#: vocabulary reading **44 -> 46** — a fifth direction, and the only one where the backlog and
#: the alphabet move *opposite* ways. Every entry above has them falling together, holding
#: together, or one holding while the other moves. Here the backlog falls by one and the
#: alphabet grows by two, because the single name that left was gating four rows and the three
#: that replaced it gate one each: `Edit ▸ Options ▸ Compiler...` runs, and `AVI...`, `Save`
#: and `Save XY Coordinates...` re-file onto the three places their macro arms actually stop.
#:
#: This is #502's entry three paragraphs up with nothing built *at all* — that ticket at least
#: transcribed two method tails. `ij.gui.MultiLineLabel` is as absent today as it was; what
#: changed is that `generic_dialog.layout` is where its refusal is raised (#167) and
#: `GenericDialog.showDialog` returns above `layout` under macro options, so none of the four
#: cells was ever taken on the arm the widget walls off.
#: `docs/wayfinder/multi-line-label-rows.md` is the reading.
#:
#: **148 -> 146 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, two rows on one
#: label, and the vocabulary reading **46 -> 47** — the *opposite* direction again, one entry
#: later, and for a reason the entry above could not have: there the alphabet grew because
#: nothing was built, here it grows although something was. `ResultsTable.setDefaultHeadings`
#: gated three labels, `Measure` ran on it (two rows, one label — `Analyze ▸ Measure` and the
#: ROI popup's), and the other two re-filed onto `ij.gui.Plot` and
#: `ImageStatistics.getCentroid`. One name out, two in, two rows freed.
#:
#: **The second of those two re-filings is the one to read.** `Measure Overlay` was queued
#: behind the row it drives rather than behind the guard that decides whether it drives it:
#: `OverlayCommands.java:83` tests whether the area selection contains the overlay element's
#: centroid, and on the recorded precondition the two rectangles are disjoint, so
#: `IJ.run(imp, "Measure", "")` is never called at all. The row's measured cell is `-` on both
#: specimens and `empty_cells.py:1094` had said why for four tickets. A label can sit in this
#: backlog behind a mechanism it never reaches, and only driving the arm tells you.
#: `docs/wayfinder/measure-slots.md` is the reading.
#:
#: **146 -> 140 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, six rows at once
#: and the deepest single fall this figure has had. All six **run** -- none re-files -- and
#: they are six labels at six paths, so this moves exactly as the queue does for the first
#: time in four tickets: `About This Submenu...`, `Insert...`, `Select Next Lane`,
#: `Plot Lanes`, `Re-plot Lanes` and `Label Peaks`.
#:
#: **Half of them were filed under a mechanism they never reached**, which is the #508 entry
#: above happening again at three times the size and in the same shape: three `GelAnalyzer`
#: rows sat behind `ij.gui.ProfilePlot` while their own module's first paragraph said all
#: four of its unbuilt rows land in a guard whose whole body is `show(msg)`. A label can sit
#: in this backlog behind a mechanism it never reaches, and only driving the arm tells you --
#: the second time that sentence has been written here, and the first time it was written
#: about a *class*'s whole filing rather than one row's.
#: **140 -> 138 with [#510](https://github.com/aseeber/PyFiji/issues/510)**, two rows on two
#: labels at two paths, so this and the mechanism queue move together for a second ticket
#: running. `ij.io.FileOpener` gated three labels; `File ▸ Import ▸ Raw...` and `File ▸
#: Revert` **run** and `TIFF Virtual Stack...` re-files, which is the #508 shape exactly —
#: except for the direction the re-filing went.
#:
#: **It went *up* the call graph, and that had not happened before.** Every re-filing this
#: ledger has recorded named a statement **further down** the walk the row was already on:
#: `Measure Overlay` onto a guard above the row it drives, `Plot Z-axis Profile` onto a
#: statement lower in its own loop, the `GelAnalyzer` three onto a `show(msg)` their rows
#: reach first. This one names `TiffDecoder.getTiffInfo`, which
#: `FileInfoVirtualStack.init:78-82` calls **before** `open:115-116` reaches the class this
#: ticket built — so the row was filed behind the *second* of its two absences, and building
#: the second is what showed the first. A label can sit in this backlog behind a mechanism it
#: never reaches; the two entries above found that by driving an arm, and this one found it
#: by paying the mechanism and watching the row not move.
#: `docs/wayfinder/import-rows.md` §4 is the reading.
#: **138 -> 133 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, five rows
#: across two classes: `SimpleCommands`' four (`Results... `, `Table... `,
#: `Image to Results`, `Results to Image`) and `XYCoordinates`' one. Five is the equal-largest
#: fall this pin has taken, and the half worth the line is that four of the five were one
#: `MENU_GAPS` line -- *a live ResultsTable and its window* -- which was never one mechanism
#: but four statics of two classes under one English phrase.
#: **133 -> 132 with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one row:
#: `File > Save`, on a dispatcher built whole. It is the fourth of `ij.plugin.Commands`'
#: seven #305 rows to leave -- and the one that took the class's last *specimen-dependent*
#: backlog row with it, so `Commands` now spans two tiers where it spanned three and no
#: ticket in the backlog spans three at all. `test_the_ticket_unit_is_computed_...` is where
#: that stopped being a witness.
#: **132 -> 129 with [#519](https://github.com/aseeber/PyFiji/issues/519)**, three rows:
#: `Image > Overlay > Add Image...`, `Edit > Selection > Image to Selection...` and
#: `Image > Overlay > List Elements`. Three rows and three labels — this class has no row at
#: two paths — so the unit split that has separated this pin from the queue five times does
#: not arise, and the two fall by the same three for once. The two names behind them are the
#: last of #493's five, so the whole of `a displayed ResultsTable`'s dissolution is now paid
#: and `ij.plugin.OverlayCommands` is down to its last two backlog rows.
#: **129 -> 127 with [#518](https://github.com/aseeber/PyFiji/issues/518)**, two rows:
#: `Image > Overlay > Measure Overlay` and `Process > Math > NaN Background`. Two rows, two
#: labels, two classes and -- for the first time in this ledger -- two *kinds* of departure:
#: the first left because `ImageStatistics.getCentroid` was built, the second because
#: `a processor-level threshold` was **refuted**. This pin cannot tell them apart and neither
#: can the queue; what distinguishes them is whether anything new was transcribed, and only
#: `port_barrier` saw even half of that (`+1 def` for the first, `0` for the second).
#: **127 -> 125 with [#515](https://github.com/aseeber/PyFiji/issues/515)**, two rows:
#: `Plugins > Shortcuts > Add Shortcut... ` and `Add Shortcut by Name... `. Two rows, two
#: labels, **one class and one method** — `Hotkeys.installHotkey`, where `byName` is the
#: whole difference — which is the first departure in this ledger where the pair was
#: declared as one mechanism *in advance* and left because that declaration was right. #306
#: wrote the two labels one sentence because they *"converge on the same
#: `Menus.installPlugin` call"*; a reading that was wrong about that would have landed one
#: and left the other, and the ledger would be recording a fall of one.
#: `BACKLOG_GROUPS` does not move: `Plugins ▸ Shortcuts @ invariant` still holds
#: `Remove Shortcut...`, which waits on `Menus.uninstallPlugin` and was never the install
#: row's other half.
#: **125 -> 123 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, two rows:
#: `Edit > Selection > Enlarge...` and `Image > Properties...`. Two rows, two labels, two
#: classes, **one mechanism** — `GenericDialog.addToSameRow`, built — which is #515's shape
#: one level up: there the pair shared a class and a method, here they share only a widget of
#: a third class neither of them is. So the strongest form of *"these two will land
#: together"* is not shared code at all; it is a shared refusal **sentence**, which is what
#: `generic_dialog`'s constant was and why both modules took it by reference rather than
#: copying its words.
#:
#: `BACKLOG_GROUPS` does not move, and the reason is different for each row:
#: `Image @ invariant` keeps `Show Info...`, and `Edit > Selection @ invariant` keeps the
#: **twenty** `ij.plugin.Selection` rows that were never this ticket's. The second one is the
#: interesting half, because `TICKETS_BY_SUBMENU` *does* fall — a backlog group is keyed by
#: submenu and tier alone, where a ticket key sends a `spanning` class to its own key first.
#: The same twenty rows therefore keep the group alive and keep the submenu ticket empty.
#:
#: **123 -> 122 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one row —
#: `Edit > Paste` — and `BACKLOG_GROUPS` falls with it, 45 -> 44, because `Edit @ invariant`
#: held that row and nothing else. That is the shape #517's entry called *the one shape in
#: this ledger where a row and a line go together*, arriving a second time two submenus over,
#: and it is the first time this file has seen it twice: `Edit`'s other backlog rows are all
#: in its **submenus** (`Edit > Selection`, `Edit > Options`), which are their own keys, so
#: the top-level `Edit` group was one row deep from the day it was measured.
#:
#: **122 -> 121 with [#529](https://github.com/aseeber/PyFiji/issues/529)**, one row —
#: `Help > Refresh Menus` — and `BACKLOG_GROUPS` does **not** fall, because `Help @ invariant`
#: still holds `About ImageJ...`, the other half of #315's pair. So this is the mirror of the
#: entry above it: there a row left and took its group with it because the group was one row
#: deep, and here a row leaves a group of two. The two entries together are the whole of what
#: `BACKLOG_GROUPS` can say — it is a count of *keys with at least one row*, and the first
#: departure from a key is invisible to it while the last one is the only thing it sees.
#:
#: `TICKETS` does not move either, and for the reason the two halves of #315 were one ticket:
#: a submenu x tier ticket key holds both rows, so the key survives on `About ImageJ...`.
#:
#: **121 -> 119 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, two rows —
#: `File > Import > Text File... ` and `File > Save As > Text...` — and the two entries above
#: are the two halves this landing shows **at once**. `BACKLOG_GROUPS` falls 41 -> 40 because
#: `File > Save As @ invariant` held the second row and nothing else; `File > Import @
#: invariant` keeps `ij.plugin.URLOpener`'s rows and does not move. One commit, two rows, one
#: group — which the #527 and #529 entries needed two tickets apart to say.
#:
#: **`TICKETS` falls 44 -> 43 and `BACKLOG_GROUPS` falls too**, which is the combination the
#: #525 entry above records as the one that does *not* usually happen: there the ticket key
#: moved and the group did not, because a submenu-and-tier group survived on rows a class
#: ticket had already taken elsewhere. Here the two keys agree because the emptied key is the
#: same key under both schemes — `File > Save As @ invariant` is one submenu, one tier and one
#: class, so the group and the ticket are the same set.
#:
#: **119 -> 118 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, on one row
#: against a mechanism name that gated four. The other three stayed in this count because
#: they stayed in the queue — the backlog is a query over *unbuilt* rows and a re-file does
#: not change whether a row is built — which is #300's ruling arriving on the plainest
#: specimen it has had: a `NeedsMechanism` row that changes its mechanism moves nothing here.
#:
#: **118 -> 115 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, three rows, and
#: **`BACKLOG_GROUPS` and `TICKETS` both hold** — the first landing of three rows where
#: neither of the other two pins moves at all. The rows come out of two submenus:
#: `Analyze > Tools @ invariant` keeps `Curve Fitting...` and `Synchronize Windows`, and
#: `Image > Overlay @ invariant` keeps `Labels...` and `Overlay Options...`, so both keys
#: survive with two rows each where #526's and #528's emptied theirs by one.
#:
#: Read beside the #525 entry above, which fell by **one** row and took a group *and* a
#: ticket with it: how deep a key is decides whether a landing shows up in three pins or in
#: one, and depth has nothing to do with how many rows the landing moved.
#:
#: Derived inside the suite rather than in a script, which #538's entry asks for: a
#: throwaway `tests/test_zz_*.py` that rebuilds the window and prints the three figures,
#: because `backlog_rows` answers differently outside pytest — the fixtures are what leave
#: `executer.COMMANDS` registered.
#: **115 -> 113 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, two rows out of
#: two different submenus — `Image > Color` and `Plugins > Utilities` — and the question the
#: three pins answer together is whether either key empties. Neither does:
#: `Image > Color @ invariant` keeps `Show LUT` and `Plugins > Utilities @ invariant` keeps
#: five of its eight, so `BACKLOG_GROUPS` and `TICKETS` both hold for the **second consecutive
#: landing**, which they had never done before #537.
#:
#: Two consecutive holds is the first evidence that #537's entry above read the cause right.
#: It said depth decides whether a landing shows in three pins or in one; this landing is two
#: rows where that was three, out of submenus of six and eight where those were of four, and
#: the pins behave the same. So the thing that keeps a group alive is **how many rows the key
#: had**, not how many the ticket took — and a reader watching `BACKLOG_ROWS` alone would have
#: seen two identical-looking falls that differ by one row and by nothing else.
#: **113 -> 111 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, two rows, and
#: they are **one label at two paths** — the first landing this pin has recorded where the
#: two rows are the same string. Derived by putting the row back: `MECHANISM_GAPS` and
#: `COMMANDS` restored in memory and the backlog re-queried, which gives
#: `rows 113 -> 111`, `key groups 39 -> 39`, `class groups 64 -> 63`, keys
#: `Edit > Options @ invariant 15 -> 14` and `<roipopup> @ invariant 4 -> 3`.
#:
#: **So `BACKLOG_GROUPS` holds for the third consecutive landing** and for a reason the two
#: entries above did not have available: there both keys survived because each kept rows of
#: its own; here the two keys are fifteen and four deep and a two-row landing takes one from
#: each. A landing that took two rows out of *one* fifteen-deep key would look identical in
#: this pin and different in every other, which is the sharpest form yet of its own standing
#: sentence — this count is not a measure of how much a landing moved.
#: **111 -> 110 with [#538](https://github.com/aseeber/PyFiji/issues/538)**, one row —
#: `Plugins > Utilities > Monitor Events...` — with `BACKLOG_GROUPS` flat at 39 and `TICKETS`
#: flat at 41 **on both of its spellings**, 24 by class and 17 by submenu. That last part is
#: the entry worth keeping: `ij.plugin.EventListener` had exactly one backlog row, so it was
#: never `spanning` and was never a class key at all — the row's ticket was
#: `Plugins > Utilities @ invariant`, a submenu key that keeps six of its seven
#: (`Benchmark`, `Control Panel...`, `ImageJ Properties`, `Monitor Memory...`, `Search...`
#: and `Threads`). So a class leaving the backlog **entirely** moved `TICKETS_BY_CLASS` by
#: zero, which is the exact complement of #526's finding: there a class left `spanning` and
#: `TICKETS_BY_CLASS` fell while `TICKETS_BY_SUBMENU` held. The two together say what the
#: rival schemes actually disagree about, and it is not how many rows a class has — it is
#: how many *groups* it has.
#:
#: **So `BACKLOG_GROUPS` holds for a fourth consecutive landing**, by a fourth route: #537's
#: two keys each kept rows of their own, #535's did too, #539's two keys were fifteen and
#: four deep and lost one each, and here a seven-deep key loses one. Four landings, four
#: reasons, one number — which is this pin's standing sentence demonstrated rather than
#: asserted: it is not a measure of how much a landing moved.
#:
#: All four were derived by running `backlog_rows`/`backlog_groups`/`tickets` **inside the
#: suite** rather than by reading the keys, and that was not pedantry: the same calls in a
#: plain script answer about a different tree, because the fixtures are what leave
#: `executer.COMMANDS` registered. A backlog figure derived outside the suite is a figure
#: about a different registry.
#:
#: **110 -> 109 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, and
#: `BACKLOG_GROUPS` holds at 39 for a **fifth** consecutive landing by a fifth route — and
#: this one is the narrowest the hold can be. The key is
#: `('Analyze > Tools', 'specimen-dependent')`, it held **two** rows, and after the landing it
#: holds **one**: `Calibration Bar...`, `ij.plugin.CalibrationBar`. The four routes above were
#: two keys each keeping rows (#537), the same (#535), two keys fifteen and four deep losing
#: one each (#539), and a seven-deep key losing one (#538); this is a **two**-deep key losing
#: one, so the group survives by a single row and the next landing in this submenu at this
#: tier takes `BACKLOG_GROUPS` with it.
#:
#: Which is worth stating now rather than when it happens, because the surviving row cannot
#: be taken: `Calibration Bar...` is `NeedsMechanism` on `Java2D's antialiased coverage`
#: (#526), one of the two names in the queue that needs a rasteriser matched pixel for pixel.
#: So this pin's next move is blocked behind the hardest entry in the vocabulary, and a reader
#: watching it hold should not read that as this submenu being short of work. Derived by
#: querying `backlog_rows` in the suite for that key, not inferred from the group count.
#:
#: **106 -> 105 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and
#: `BACKLOG_GROUPS` holds at 37 for a **sixth** consecutive landing by the widest route it has
#: had: the key is `('File > Save As', 'specimen-dependent')`, it held **five** rows and now
#: holds **four** — `Gif...`, `Jpeg...`, `PNG...` and `AVI... `. The six routes are now two
#: keys each keeping rows, the same, two keys losing one each, a seven-deep key losing one, a
#: two-deep key losing one, and a five-deep key losing one. `TICKETS` holds at 37 on both
#: spellings (20 by class, 17 by submenu) because `ij.plugin.filter.Writer` still backs three
#: rows of this key, so neither the class key nor the submenu key empties — the exact
#: complement of #549, where a one-row class emptied its class key and the submenu key
#: survived. A ticket count is a count of **keys**, and a landing moves it only when it takes
#: the last row of one.
#: **105 -> 104 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and
#: `BACKLOG_GROUPS` holds at 37 for a **seventh** consecutive landing — by the **first
#: repeated route** in the seven. The key is `('Analyze > Tools', 'invariant')`, it held
#: two rows and now holds one, `Curve Fitting...`; #549 held the pin the same way, on the
#: *other* key of the same submenu (`specimen-dependent`, left holding `Calibration
#: Bar...`). So this submenu has now paid the two-deep-key route twice, once per tier,
#: and both of its keys are one row from emptying. Derived rather than inferred:
#: `backlog_groups` answers `['Curve Fitting...']` for that key after the landing.
#:
#: `TICKETS` holds at 37 on both spellings (20 by class, 17 by submenu), and **neither
#: scheme moves, which is a third answer beside #549's and #546's.** #549 was a one-row
#: class whose class key emptied while the submenu key survived; #546 was a three-row
#: class that survived under both. This row's class backs one backlog row, so `tickets()`
#: never keyed it by class at all — it was inside `('submenu', 'Analyze > Tools',
#: 'invariant')` together with `Curve Fitting...`, which survives it. A one-row class can
#: therefore leave without either census noticing, which is the case the two rival rules
#: agree on for a reason neither of them is about. They have still not separated since
#: #508.
#: **104 -> 102 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and it is the
#: first **two-row** fall this pin has recorded since the ledger started tracking which key
#: each one emptied. The two rows are `Process > Noise > Remove Outliers...` and
#: `Process > Math > Gamma...`, freed by two mechanisms retiring on one commit, and the
#: honest reading of a multi-row landing is in `TICKETS`' own entry below: a fall of one in
#: a key census is no longer attributable by subtraction, so the keys were listed.
#:
#: **102 -> 101 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, and
#: `BACKLOG_GROUPS` holds at 36. The key is `('Analyze', 'invariant')`, it held **five**
#: rows and now holds four — which repeats #546's five-deep route exactly, so the ninth
#: consecutive landing to leave `BACKLOG_GROUPS` standing does it by a route one of the
#: eight before it had already used. The reading that survives all nine is the same one:
#: this pin falls by the rows a landing frees and that one holds unless the key empties, so
#: a long run of holds is evidence that landings keep arriving in **crowded** submenus and
#: about nothing else.
#:
#: `TICKETS` holds at 36 on both spellings (20 by class, 16 by submenu), and it is
#: **#547's answer repeated rather than a fourth**: `ij.plugin.filter.ScaleDialog` backs
#: exactly one backlog row, so `tickets()` never keyed it by class — it sat inside
#: `('submenu', 'Analyze', 'invariant')` with four others, all four of which survive. The
#: repeat is worth a line because of what it is *not*: #547's key had two rows and left the
#: pin one landing from moving, and this one had five, so the same route reaches a very
#: different place depending on a number no ticket census prints. The two rival ticket
#: rules have still not separated since #508.
#:
#: **101 -> 98 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, the largest fall
#: this pin has taken from a single class, and `BACKLOG_GROUPS` falls with it to 35 after
#: nine consecutive holds. `ij.plugin.frame.ContrastAdjuster` is
#: `Brightness/Contrast...`, `Window/Level...` and `Color Balance...` at three arguments and
#: all three run, so the three rows come out of one submenu at two tiers:
#: `('Image > Adjust', 'invariant')` empties and `('Image > Adjust',
#: 'specimen-dependent')` keeps `Threshold...`.
#:
#: What breaks here is the ninth-consecutive-hold reading one paragraph up — *landings keep
#: arriving in crowded submenus* — and it breaks in the direction that reading could not
#: predict. `Image > Adjust` is a **crowded** submenu (seven ij1-backed rows) and it lost a
#: group anyway, because crowding is counted per submenu and a group is keyed per
#: `(submenu, tier)`. So the run of holds was never about how full a submenu was; it was
#: about whether a landing's rows happened to share a tier with a row it did not free, which
#: is a property of the *reference* and not of the menu.
#:
#: **98 -> 97 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, and **97 -> 95
#: with [#561](https://github.com/aseeber/PyFiji/issues/561)**, which is a two-row fall from
#: **two classes in one submenu** where #554's three-row fall came off one class. Every
#: reading of this pin holds flat beside it: `BACKLOG_GROUPS` stays at 34 and `TICKETS` at
#: 34/18/16, because `Process > Batch` keeps `Macro... ` and `Virtual Stack...` — the two
#: rows that re-filed rather than ran — so neither of its `(submenu, tier)` keys empties and
#: the class half is untouched for the reason #553's paragraph gives: `ij.plugin.BatchMeasure`
#: and `ij.plugin.BatchConverter` each back exactly **one** backlog row, so `tickets()` never
#: keyed either by class.
#:
#: **The new thing is that the rows that stayed are what kept the keys**, and they stayed by
#: being re-filed onto a different mechanism rather than by being untouched. #554 broke
#: *landings arrive in crowded submenus*; this one tests what replaced it — *whether a
#: landing's rows share a tier with a row it did not free* — in the case where the rows it did
#: not free are rows the same ticket **moved**. They do share the tier, the groups hold, and
#: the prediction is confirmed on an input it was not derived from.
#: **95 -> 93 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, two rows on one
#: mechanism retiring. Both halves of `GenericDialog.addTextAreas`' label count that could
#: leave the backlog did; the other two labels on that name (`Process > Batch`'s) re-filed
#: onto `ij.macro.Interpreter` and stay here, which is why a four-label retirement is a
#: two-row fall. `tools/command_survey.py`'s `MECHANISM_NAMES` entry is where that split is
#: argued.
#:
#: **93 -> 92 with [#564](https://github.com/aseeber/PyFiji/issues/564)**, and it is the
#: smallest move this pin can make for the largest class any landing has taken: 1244 lines
#: of `ij.plugin.filter.ParticleAnalyzer` for one backlog row. The departing row was
#: `an unbuilt arm` rather than a `NeedsMechanism` entry, so the mechanism queue holds flat
#: at 52 beside this — the first fall here since #502 that takes nothing out of that total
#: at all. `BACKLOG_GROUPS` holds at 33 and `TICKETS` at 33/17/16 for the plainest reason in
#: the table's history: `Analyze @ invariant` keeps other rows, and one invariant row at one
#: path is never a class key.
#:
#: **92 -> 91 with [#563](https://github.com/aseeber/PyFiji/issues/563)** and
#: **91 -> 90 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, one row each,
#: and the pair is the cleanest control this pin has for what a *mechanism* costs. Both
#: rows left `NeedsMechanism` on the same name, `java.awt.Graphics2D's own
#: rasterisation`; the first landing built the mechanism and the second one found it had
#: been built twice over -- `getStringWidth` at #378 and `drawString` at #563 -- so the
#: second row's whole price was below the statement its refusal named. The queue cannot
#: tell those two falls apart and this pin cannot either, which is the honest reading of
#: both: **a backlog row is a row nobody has made run, and nothing here says why.**
#: **90 -> 89 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, one row —
#: `Analyze > Histogram` — and a *third* consecutive fall of one off the same queue entry
#: shape. What separates it from the two above is where the price was: #571's row turned
#: out to be paid for twice over below its own refusal, and this one's refusal named a
#: 1,110-line pair of classes and cost about 1,500 lines of Python — the first of the
#: three where the estimate in `docs/wayfinder/drawstring-rows.md` was **high**, because
#: only one of `HistogramWindow`'s seven constructors is on the row's path.
#: **89 -> 88 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, one row on a
#: mechanism that did **not** retire, a *fourth* consecutive fall of one, and the clearest
#: case this table has of why its number and the queue's are not one number. `an ImageIO
#: encoder` gated `PNG...` and `Jpeg...`; the first runs and the second is untouched, so the
#: vocabulary holds at 26 while the mechanism queue and this pin each fall by the one label
#: that left. `BACKLOG_GROUPS` holds at 33 and `TICKETS` at 30/14/16 for the reason #564's
#: paragraph gives one submenu over: `File > Save As @ specimen-dependent` keeps `Gif...` and
#: `Jpeg...`, and `ij.plugin.filter.Writer` is still a class key because it still backs more
#: than one backlog row.
#:
#: **88 -> 87 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, one row -- a
#: *fifth* consecutive fall of one -- and the first of the five that takes a
#: `(submenu, tier)` **group** with it. `Analyze @ specimen-dependent` was down to its last
#: row: `Surface Plot...` left it at #563 and `Plot Profile` was what remained, so
#: `BACKLOG_GROUPS` falls 33 -> 32 for the first time in eight landings and the rival score
#: one test below falls with it.
#:
#: Read against #569's paragraph directly above, the pair is the control: that one said
#: *"the menu this landing emptied a class out of is the one menu where emptying a class
#: costs no group at all"*, because the tier was still spelled by two other rows. One of
#: those two was this row. So a group's cost is not a property of the menu but of **how many
#: rows are left under the key**, and the same submenu can answer both ways two landings
#: apart.
#:
#: **87 -> 86 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one row, and
#: `BACKLOG_GROUPS` falls with it, 32 -> 31. `Process @ specimen-dependent` empties:
#: `Macro...` was the last row the backlog had at that key, out of a `Process ▸ Math`
#: submenu that holds nineteen menu rows.
#:
#: **Two consecutive landings have now emptied a group, which has not happened before.**
#: The eight before #570 could not move this pin at all; #570 emptied
#: `Analyze @ specimen-dependent` and this one empties `Process @ specimen-dependent`, and
#: both times the dying key was the *last* row of a class whose other rows had all been
#: built years of tickets earlier. So the shape that empties a group is a class finishing,
#: not a class arriving — which is why eight one-row landings in a row could not do it.
#:
#: **86 -> 85 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one row, and
#: `BACKLOG_GROUPS` falls with it, 31 -> 30: `Image > Hyperstacks @ invariant` empties.
#: **Three consecutive landings have now emptied a group**, where eight in a row before #570
#: could not move that pin at all.
#:
#: And the third is the one that qualifies the rule the two above it agreed on. Those two
#: said the shape that empties a group is *a class finishing*, and they meant a class whose
#: other rows had been built tickets earlier — `ij.plugin.Profiler`'s last row and
#: `ij.plugin.filter.ImageMath`'s last of nineteen. Here the class finishes too, but its two
#: rows ran **263 tickets apart** off one statement, and the key dies because the submenu
#: itself is down to three rows of which this was the last unbuilt. So what empties a group
#: is a *key* running out, and a class finishing is the commonest way that happens rather
#: than the only one.
#:
#: **85 -> 84 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, one row, and
#: `BACKLOG_GROUPS` **holds** at 30 — which ends the three-landing run of group-emptying
#: and is the entry. `File > Import @ invariant` loses `TIFF Virtual Stack...` and keeps
#: `AVI...`, so the key survives on one row.
#:
#: The three entries above agreed that what empties a group is a key running out, and the
#: obvious corollary — *so a landing empties a group when it takes the last row* — is right
#: and useless for predicting anything, because whether a row is the last one under its key
#: is a fact about the **other** rows in its submenu and tier. This submenu has two unbuilt
#: invariant rows and the landing took one. `TICKETS` holds at 27/12/15 for the same reason
#: in both halves: `File > Import` still has a backlog row and so does `AVI_Reader`, so
#: neither the submenu key nor the class key dies. First landing in four where none of the
#: four group-and-ticket pins moves at all.
#:
#: **84 -> 83 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one row, and all
#: four group-and-ticket pins move: `BACKLOG_GROUPS` 30 -> 29
#: (`Image > Stacks > Tools  @ specimen-dependent` empties), `TICKETS` 27 -> 26 and
#: `TICKETS_BY_CLASS` 12 -> 11 (`ij.plugin.StackPlotter` finishes) with
#: `TICKETS_BY_SUBMENU` flat.
#:
#: Which is the entry directly above answered in one landing. That one said a landing empties
#: a group only when it happens to take the last row under a key, *and that this is a fact
#: about the other rows rather than about the landing*. Here one row empties **both** kinds
#: of key at once — the submenu-and-tier one and the class one — and the only reason is that
#: `ij.plugin.StackPlotter` backs exactly one row and that row was the last unbuilt
#: `specimen-dependent` one in `Image > Stacks > Tools `. A one-row class is where the two
#: keys coincide, so the maximum this pin's neighbours can move on a one-row landing is
#: exactly what happened here, and the two landings bracket the range.
#: **83 -> 81 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, two rows on one
#: landing for the first time since #562, and the pair is the entry above's own corollary
#: read from the only angle it had not been: the two rows are in **different submenus**
#: (`Image > Color` and `Plugins > Macros`) and share a class with neither each other nor
#: anything else in the backlog. So a landing can take two rows and move no group-and-ticket
#: pin by two, because the thing those pins key on is where a row *sits* and the thing that
#: freed these two is what they *stop at*.
#:
#: **81 -> 80 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, one row, and the
#: *ticket* pins move while `BACKLOG_GROUPS` **holds** at 29: `TICKETS` 26 -> 25 off the
#: class half (`ij.plugin.ZAxisProfiler` backs one row and finishes) with
#: `TICKETS_BY_SUBMENU` flat, and `Image > Stacks @ specimen-dependent` survives because
#: `Measure Stack...` is still unbuilt under it.
#:
#: Which is the pair of entries above measured against each other once more, and the
#: reading that survives both is the narrow one: a one-row class always kills a class key,
#: and whether it also kills a submenu key is a fact about the *other* rows in that
#: submenu and tier. #579's one-row class killed both because its submenu had nothing else
#: left; this one kills one because `Image > Stacks` still has a row behind
#: `IJ.setAutoThreshold`. Same shape of landing, two different answers, and neither of them
#: is a property of the landing.
#:
#: **80 -> 79 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one row —
#: `Analyze > Tools > Curve Fitting...` — and the first of this file's one-row landings in
#: four where the row's class is **not** what the ticket key was made of. See `TICKETS`.
#:
#: **84 -> 83 with [#579](https://github.com/aseeber/PyFiji/issues/579) and 79 -> 78 with
#: [#589](https://github.com/aseeber/PyFiji/issues/589)**, one row each.
#:
#: #589 is `Help > About ImageJ...`, and `BACKLOG_GROUPS` falls with it, 28 -> 27:
#: `Help @ invariant` empties, because `Refresh Menus` ran at #529 and this was the only
#: other row under the key. So #315's two rows are also this group's two rows, and the
#: group outlived the first of them by ten tickets.
#:
#: **A first draft of this entry claimed the group held, and the pin caught it**, which is
#: worth keeping because the claim was not careless — `Help` has `Update ImageJ...` under
#: it, and it is `NoFaithfulForm`. The reasoning that fails is *"a key survives while any
#: unbuilt row remains"*: `backlog` is not the unbuilt rows, it is the rows a ticket could
#: be written for, and a `NoFaithfulForm` row is ruled out of it by `executer`'s own
#: verdict. The two sets differ exactly where this entry guessed they did not.
#:
#: **78 -> 77 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one row —
#: `Image > Stacks > Measure Stack...` — and `BACKLOG_GROUPS` does **not** fall with it,
#: because `Image > Stacks @ specimen-dependent` still has `Orthogonal Views` under it.
#: The fifth one-row landing in six, and the first of them whose class is the backlog's
#: own hub: see `test_one_ij1_class_still_spans_more_groups_than_any_other`, where this
#: row is worth six residual pairs to the rival rule and nothing at all to the chosen one.
#: **77 -> 76 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, one row off
#: one landing, the ordinary shape.
#:
#: **76 -> 75 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, one row —
#: `Analyze > Distribution...` — and `BACKLOG_GROUPS` does **not** fall with it, because
#: `Analyze @ invariant` still has rows under it. The seventh one-row landing in eight,
#: and the first whose row leaves a submenu with **nothing refusing left in it at all**:
#: `Analyze`'s own four rows are now four that run (`analyze-rows.md` §0a), so the group
#: key survives on rows of other submenus under the same tier rather than on anything of
#: this one's. A group key is (submenu, tier) and a *menu* emptying is invisible to it,
#: which is the same insensitivity #596 recorded from the other side.
BACKLOG_ROWS = 75


def test_the_backlog_is_a_query_and_its_groups_partition_it(app):
    """ADR 0014:147's *"a query against the reference rather than a list somebody typed"*.

    Tier 1 — the vendored floor's own tree, no install — and the subject is
    `command_survey.backlog_rows`, the same function `--pane backlog` prints. Asserted here as
    well as in the tool because `--check` and the suite fail for different readers.

    **THE PARAGRAPH THAT STOOD HERE SAID THE PARTITION IS NOT A TAUTOLOGY, AND IT WAS**
    ([#237](https://github.com/aseeber/PyFiji/issues/237)). It claimed the two sides are built
    by different walks — the rows from `classify_row` over PyFiji's widget tree, the keys from
    `command-effects.tsv`'s `tier` column. By the time `backlog_groups` runs, `tier` is a plain
    field on each row and `groups` is built from the `backlog` list three lines above it, so
    `sum(len(g["rows"])) == len(backlog)` and the path-set equality are properties of that
    function's loop. Measured: rewriting every `tier` in the reference to a value nothing spells
    leaves both green, and so does deleting every data row of it. The tool's copy of the same
    two lines carried the same denial in the same words, which is what kept both alive through
    review.

    What survives is what a group key can actually be wrong about — `BACKLOG_GROUPS`, which a
    respelled tier moves by splitting or emptying a group, and the key's own **vocabulary**,
    which is the drift perturbation's own signature. `command_survey.TIERS` is that vocabulary,
    and 41 of the 71 keys fall outside it under the drift.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    counted = partition_of(rows)
    assert len(backlog) == BACKLOG_ROWS
    # **The backlog is a slice of the partition minus the scope floor, and the difference is
    # named rather than subtracted** ([#151](https://github.com/aseeber/PyFiji/issues/151)).
    # It used to be a strict slice and the equality was the drift guard between `BACKLOG` and
    # `PARTITION`. It is not one any more, and the reason is a real disagreement rather than a
    # bookkeeping choice: the partition asks PyFiji's **own** tree what a click reaches, and at
    # the vendored floor these two rows are ij1's `Compiler` and `Memory`, so they classify
    # `NotBuilt`. The *inventory* asks the running Fiji, which answers both from
    # `sc.fiji.compat` — so they are the plugin arm's rows and not this map's.
    #
    # Asserting the set rather than a count is what keeps the guard: a difference of two would
    # also be produced by `BACKLOG` and `PARTITION` drifting apart on any other pair of rows.
    # **One predicate, and it is the tool's** ([#169](https://github.com/aseeber/PyFiji/issues/169)).
    # This was the formula spelled out here, and spelled out again in
    # `tests/test_no_faithful_form.py`, and it was missing the guard both times: the floor is
    # keyed by **label** and 32 labels sit on more than one row, so a row that does not send
    # its own label must not vote. Without it `Help > Examples > Java > Plugin` puts `Plugin`
    # on the floor and takes four rows of real ij1 work out of the backlog.
    floor = command_survey.scope_floor()
    in_buckets = {r["label"] for r in rows
                  if r["kind"] not in command_survey.STRUCTURAL
                  and command_survey.classify_row(r, executer.COMMANDS)
                  in command_survey.BACKLOG}
    assert in_buckets - {r["label"] for r in backlog} == in_buckets & floor
    assert len(backlog) == sum(counted[b] for b in command_survey.BACKLOG) - len(
        in_buckets & floor)
    assert {r["bucket"] for r in backlog} <= set(command_survey.BACKLOG)

    groups = command_survey.backlog_groups(backlog)
    assert len(groups) == BACKLOG_GROUPS
    # Every group key is a real submenu at a tier this tool can spell — no blanks, which is what
    # `NO_REFERENCE_ROW` and `NOT_MEASURED` exist to prevent. A group keyed on `""` would read
    # as a submenu called nothing and sort to the top of the queue; a key at a tier outside
    # `TIERS` is the reference having drifted out from under the join.
    assert all(submenu and tier in command_survey.TIERS for submenu, tier in groups)
    assert set(command_survey.TIER_SHORT) == set(command_survey.TIERS)


def test_six_rows_carry_an_entry_that_was_read_under_another_rows_label():
    """[#169](https://github.com/aseeber/PyFiji/issues/169) — the pair ADR 0018 SS72 did not check.

    `command-inventory.tsv`'s `entry` is `Menus.getCommands().get(label)`, and a click sends
    `getActionCommand()` (`ImageJ.java:358`, `:383`) — the same string for every row but the 85
    `Menus.addExample` writes a filename into (`:406-411`). Six of those 85 share a label with a
    row that has a real table entry, so their `entry` cell is another row's target.

    **Four of the six are the ones that matter**, and it is not the pair the ticket named: the
    two `Plasma Cloud` siblings borrow a `script:` entry PyFiji has delegated to the plugin arm,
    while `Plugin`, `Plugin Filter`, `Plugin Frame` and `Plugin Tool` borrow
    `ij.plugin.NewPlugin` — a class this project intends to build, which is a landmine rather
    than a wrong sentence. Asserted as a **set**, so a new collision is a failure and not a
    number that quietly grows.

    ADR 0018 SS72's own claim is asserted here too, in both directions: no duplicated label
    disagrees on its table entry (true by construction — one label, one lookup) and 22 of the 32
    do disagree on the action command. A check of the second pair is what this file lacked.
    """
    items = [r for r in command_survey.leaves() if r["kind"] == "item"]
    six = {r["path"]: (r["action"], r["entry"]) for r in items
           if command_survey.sends(r) != r["label"] and r["entry"] != "NONE"}
    assert six == {
        "Help > Examples > Java > Plugin":
            ("My_Plugin.java", 'ij.plugin.NewPlugin("plugin")'),
        "Help > Examples > Java > Plugin Filter":
            ("Filter_Plugin.java", 'ij.plugin.NewPlugin("filter")'),
        "Help > Examples > Java > Plugin Frame":
            ("Plugin_Frame.java", 'ij.plugin.NewPlugin("frame")'),
        "Help > Examples > Java > Plugin Tool":
            ("Prototype_Tool.java", 'ij.plugin.NewPlugin("plugin-tool")'),
        "Help > Examples > JavaScript > Plasma Cloud":
            ("Plasma_Cloud.js", "script:Examples/Plasma_Cloud.rb"),
        "Help > Examples > Java > Plasma Cloud":
            ("Plasma_Cloud.java", "script:Examples/Plasma_Cloud.rb"),
    }
    # None of the six is credited to the class its borrowed entry names, and all 85 read
    # alike — `Editor.openExample` answers every one of them off the ladder. The population
    # is `generator == "examples"` and **not the path**: `Help ▸ Examples ▸ Open as Panel` sits
    # in the same submenu and is an ordinary props row, `ij.plugin.SimpleCommands("opencp")`,
    # with no action command — so a path prefix would drag a real ij1 row in.
    examples = [r for r in items if r["generator"] == "examples"]
    assert len(examples) == 85
    for row in examples:
        assert command_survey.kind_of(row) == "no command-table entry", row["path"]
    backed = collections.Counter(
        r["klass"] for r in items
        if command_survey.kind_of(r) in command_survey.IJ1_KINDS)
    assert backed["ij.plugin.NewPlugin"] == 9, "the nine rows Plugins > New and File > New own"

    # ADR 0018 SS72, both pairs.
    by_label = collections.defaultdict(list)
    for row in items:
        by_label[row["label"]].append(row)
    dupes = {lab: rs for lab, rs in by_label.items() if len(rs) > 1}
    assert len(dupes) == 32
    assert [lab for lab, rs in dupes.items()
            if len({r["entry"] for r in rs}) > 1] == []
    assert sum(1 for rs in dupes.values()
               if len({command_survey.sends(r) for r in rs}) > 1) == 22


def test_a_row_that_does_not_send_its_own_label_gets_no_vote_on_the_floor():
    """The guard inside `scope_floor`, fired in both directions.

    Without it the floor is a label-keyed set built from rows, so one row can speak for a label
    it is not about — and the four `Help > Examples > Java > Plugin*` rows would evict
    `Plugins > New > Plugin*` from the backlog. `BACKLOG_ROWS` is the number that would move,
    which is why the guard lives in the tool and not in this file.
    """
    unguarded = {r["label"] for r in command_survey.leaves()
                 if command_survey.kind_of(r) not in command_survey.IJ1_KINDS}
    floor = command_survey.scope_floor()
    assert floor < unguarded
    # The withdrawn votes are exactly the `Help ▸ Examples` labels — 58 of them over 85 rows,
    # since the tree repeats a name in five languages — less the one a *voting* row also owns.
    # A label nothing sends is not a command, so it has no business in a set of commands with
    # no ij1 source behind them; `Plasma Cloud` stays because `Plugins ▸ Examples ▸ Plasma
    # Cloud` sends it and is the bridge's.
    example_labels = {r["label"] for r in command_survey.leaves()
                      if r["generator"] == "examples"}
    assert len(example_labels) == 58
    assert unguarded - floor == example_labels - {"Plasma Cloud"}
    assert example_labels & floor == {"Plasma Cloud"}
    # And the four that would have cost the backlog its rows are in the withdrawn set.
    assert {"Plugin", "Plugin Filter", "Plugin Frame",
            "Plugin Tool"} <= unguarded - floor
    # And the labels the guard keeps out really are ij1's on the row that owns them.
    inventory = {r["path"]: r for r in command_survey.leaves()}
    for label in ("Plugin", "Plugin Filter", "Plugin Frame", "Plugin Tool"):
        own = inventory[f"Plugins > New  > {label}"]
        assert command_survey.sends(own) == label
        assert command_survey.kind_of(own) in command_survey.IJ1_KINDS
    # And the two rows the floor exists for are still on it.
    for label in ("Compile and Run...", "Memory & Threads..."):
        assert label in floor, label


def test_no_row_in_the_backlog_reads_as_never_measured(app):
    """[#165](https://github.com/aseeber/PyFiji/issues/165) from the pane's side: after the
    join moved to the path, `(no reference row)` is empty over the whole backlog.

    **The claim is worth a test of its own because of what the string means.** `(not measured)`
    is a row the sweep drove and could not tier; `(no reference row)` is *"nobody has ever
    driven this"*, which is the strongest thing this pane can say about a row's evidence, and
    `CONTEXT.md`'s fifteenth caution is that the two absences are different facts. Three rows
    carried it while their command sat measured in the same file.

    **And the residue is named rather than re-derived.** The only two rows Fiji's effect
    reference genuinely has no line for are `Edit ▸ Options ▸ Memory & Threads...` and
    `Plugins ▸ Compile and Run...`, and they are not here to be counted: `IJ_Props.txt` gives
    both `ij.plugin.*` classes and the install retargets them to `sc.fiji.compat`, so
    [#151](https://github.com/aseeber/PyFiji/issues/151)'s scope floor already delegated them
    to ADR 0020's plugin arm. Asserted from both ends — absent from the reference, and dropped
    by the floor — so that an emptiness which arrived for the right reason cannot later be
    read as the sweep having covered them.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    assert [r["path"] for r in backlog
            if r["tier"] == command_survey.NO_REFERENCE_ROW] == []
    # `(not measured)` is *not* asserted empty — those four rows were driven and the outcome
    # column says why, which is a finding about the sweep and not about this join.
    assert {r["label"] for r in backlog
            if r["tier"] == command_survey.NOT_MEASURED} == {
        "Print...", "Quit", "Reset... "}
    # **`Select Next Lane` was the fourth until
    # [#509](https://github.com/aseeber/PyFiji/issues/509)**, and of the four it was the one
    # whose `(not measured)` tier came from a *harness* failure rather than from the row:
    # `tools/command_effects.js:855-866` records that the sweep's dismisser was dead by then,
    # so the cell reads `TIMED OUT` because ij1 was waiting on a human. The row runs now and
    # is graded on the two state columns, which is the only part of that cell the instrument
    # actually took. The three that remain are untouched and none of them is of that kind.

    by_path = command_survey.effects_by_path()
    inventory = {r["path"]: r for r in command_survey.leaves()}
    for path in ("Edit > Options > Memory & Threads...", "Plugins > Compile and Run..."):
        assert path not in by_path, path
        assert inventory[path]["klass"].startswith("sc.fiji.compat."), path
        assert path not in {r["path"] for r in backlog}, path

    # The rows the join moved, by name and with the class they were missing. `moved_nothing`
    # is the independent half: it comes from the reference's own `after_a`/`after_b` cells rather
    # than from the tier, so it says the join landed on a *measurement* and not just on a row —
    # and it reproduces #165's own table, where two of the three had moved something and
    # `ROI Properties... ` had not.
    #
    # **Three became two with [#288](https://github.com/aseeber/PyFiji/issues/288)**, and the
    # one that left is the one that says the join is still doing its work.
    # `<roipopup> > Add to Overlay` was the join's first repair and had no inventory entry at
    # all; it left the backlog without ever having a row of its own built, because the label
    # its click sends is `Add Selection...` and that one runs now. #295 emptied one of these
    # the same way and the sibling test below records the shape: this population is the work
    # that is left, so every row ticket shrinks it. What is asserted is therefore the pair
    # that remains **and** that the third is gone for the right reason — out of the backlog
    # and answered by a built label, rather than out of the join.
    moved = {r["label"]: (r["klass"], r["arg"], r["tier"], r["moved_nothing"])
             for r in backlog if r["path"].startswith("<roipopup> > ")}
    assert "Add to Overlay" not in moved
    factory, _entry = executer.COMMANDS["Add Selection..."]
    assert executer.is_built(factory, "Add Selection...")
    assert moved["Add to ROI Manager"] == (
        "ij.plugin.Selection", "add", "invariant", False)
    assert moved["ROI Properties... "] == (
        "ij.plugin.Selection", "properties", "invariant", True)


def test_the_label_join_still_disagrees_with_the_path_join_over_the_backlog(app):
    """The other half of [#165](https://github.com/aseeber/PyFiji/issues/165), which cost
    nothing until [#169](https://github.com/aseeber/PyFiji/issues/169) and is the half
    worth a ratchet.

    **This test was called `..._is_still_wrong_on_twelve_rows_and_now_costs_four` and the
    twelve became eleven**, which is the thirty-second caution again and one test down from
    where the file already records it: a count in a *name* cannot be read off anything.
    The population is `backlog_rows`, so **every row ticket shrinks it** —
    [#295](https://github.com/aseeber/PyFiji/issues/295) built
    `Image ▸ Zoom ▸ Original Scale`, whose `<popup>` twin was one of the eight, and the
    collision left with the row. The ratchet is self-extinguishing in the same way ADR 0021's
    mark is, and for the same reason: its subject is the work that is left.

    **Eleven became ten with [#321](https://github.com/aseeber/PyFiji/issues/321)**, and the
    row that left is `Plugins ▸ Utilities ▸ Find Commands...` — a menu-bar row with a `<popup>`
    twin, so it was one of the eight inert-for-a-good-reason pairs. Its two siblings in the
    same submenu, `Control Panel...` and `Monitor Memory...`, are still here: their rows are
    discharged but they **refuse**, so they stay in `backlog_rows` and their collisions stay
    with them. That is the same asymmetry `BACKLOG_ROWS` records from the other side — a
    ticket that discharges eight rows takes one of them out of this population.

    Three rows read `(no reference row)` and were the visible defect. Twelve more took their
    `klass`, `arg` and `iface` from **the other row of a label pair** —
    `Plugins ▸ Utilities ▸ Search...` from `<popup> > Search...`, `Plugins ▸ New ▸ Plugin` from
    `Help ▸ Examples ▸ Java ▸ Plugin`, and ten like them — and every pair is the same command at
    two paths, so nothing was wrong in the output. A silent defect that happens to be inert.

    So this asserts both halves: that the two joins still disagree on twelve rows (the label is
    not a key here — the inventory has 32 labels at more than one path) and that all twelve
    still agree on every column the pane reads. **The second is the finding.** A thirteenth
    pair whose two rows are *different* commands would put a wrong class in the ticket queue
    with nothing else to notice it, and would fail here as a disagreement rather than as a
    count — which is why the class comparison is asserted and not just the number.

    **And the twelve are two kinds of inert, which is why the split is asserted too.** Eight are
    a menu-bar row and its `<popup>` twin — genuinely one command at two paths, so agreement is
    a fact about Fiji. The other four are `Plugins ▸ New ▸ Plugin` and its three siblings, and
    they agreed for a *worse* reason: `command-inventory.tsv`'s `entry` column is
    `Menus.getCommands().get(label)`, so `Help ▸ Examples ▸ Java ▸ Plugin` — whose action command
    is the filename `My_Plugin.java` and which has no table entry at all — was given
    `ij.plugin.NewPlugin("plugin")` and the props key `new_05 Plugin,...` off the *other* row's
    label. The second file agreed with the first by committing the same defect.

    **[#169](https://github.com/aseeber/PyFiji/issues/169) has landed and this is where it
    shows.** `kind_of` reads the key a click sends now, and `action` is the one column the
    inventory did *not* copy off the other row's label — so the four still agree on `klass`,
    `arg` and `iface`, and no longer agree on whether there is ij1 source behind the row. The
    previous version of this test asserted `kind_of` agreement over all twelve, which is the
    sentence #165 wrote to be falsified: *"asserted so that the four stop being counted as
    evidence of harmlessness once it is"*. Eight twins still agree on everything, because
    they really are one command at two paths.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    leaves = command_survey.leaves()
    by_label = {r["label"]: r for r in leaves}
    by_path = {r["path"]: r for r in leaves}
    assert len(by_path) == len(leaves), "the path is a key; that is why the join moved to it"
    # 32 labels sit at more than one path and they cost 42 rows, because eight of them sit at
    # three or more — `Sphere` at five. Both ends, since the label join loses one row per extra
    # copy and reports the *last* one loaded, and neither number implies the other.
    repeated = collections.Counter(r["label"] for r in leaves)
    assert sum(1 for n in repeated.values() if n > 1) == 32
    assert len(leaves) - len(by_label) == 42

    at_path = command_survey.popup_at_path()
    # The rows whose label is in **neither** reference are the visible half of #165 and are
    # asserted by name one test up. Excluded here rather than folded in, because a lookup that
    # returns nothing and one that returns the wrong row are the two absences again.
    #
    # **Three became two with [#288](https://github.com/aseeber/PyFiji/issues/288)**, which is
    # this docstring's own *"every row ticket shrinks it"* arriving on the population above
    # rather than on the collision list below. `<roipopup> > Add to Overlay` left because the
    # label its click sends, `Add Selection...`, is built — so the row is out of the backlog
    # while its label is still in neither reference. The defect #165 named is unchanged and
    # has one fewer row to show it on.
    missing = {r["path"] for r in backlog if r["label"] not in by_label}
    assert missing == {"<roipopup> > ROI Properties... ",
                       "<roipopup> > Add to ROI Manager"}
    collided = [(r["path"], by_label[r["label"]], by_path[at_path.get(r["path"], r["path"])])
                for r in backlog if r["path"] not in missing
                and by_label[r["label"]]["path"] != at_path.get(r["path"], r["path"])]
    # **10 became 9 with [#330](https://github.com/aseeber/PyFiji/issues/330)**, which is the
    # `BACKLOG_ROWS` asymmetry firing for the third time on this line: `Edit > Paste
    # Control...` and `<popup> > Paste Control...` were a twin pair, the bar row is built, and
    # the backlog lost the row that carried the pair into this population.
    # **9 became 5 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, and it is the
    # `BACKLOG_ROWS` asymmetry firing for the fourth time and by four rows at once. Every one
    # of the four is a `Plugins ▸ New ` row whose label also sits under
    # `Help ▸ Examples ▸ Java` -- `Plugin`, `Plugin Filter`, `Plugin Frame`, `Plugin Tool` --
    # so the twin that carried each into this population left the backlog when the row ran.
    # The defect #165 named is unchanged and has four fewer rows to show it on, which is the
    # docstring's own *"every row ticket shrinks it"* arriving in its largest instalment.
    # **5 -> 4 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, and the
    # departure is the ordinary one this docstring predicts: the pair that collided through
    # the `<popup>` twin of `Record...` left the backlog when that row ran.
    assert len(collided) == 4, [p for p, _, _ in collided]
    for path, wrong, right in collided:
        assert (wrong["klass"], wrong["arg"], wrong["iface"]) == (
            right["klass"], right["arg"], right["iface"]), path

    twins = [p for p, wrong, _ in collided if wrong["path"].startswith("<popup> > ")]
    # 8 until #295 built `Original Scale`, 7 until #321 built `Find Commands...` — both of
    # them a menu-bar row whose `<popup>` twin was one of the eight, so the whole of both
    # tickets' effect on this list is in this line. **6 until #330 built `Paste Control...`**,
    # which is the third of the same shape and the first whose twin comes from ij1's own
    # `Menus.addPopupMenu` rather than from Fiji's props popup — the distinction
    # `test_a_popup_row_whose_label_is_built_is_not_counted_as_running` had to draw.
    # **5 -> 4 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, the same shape a
    # fourth time: a menu-bar row ran and took its `<popup>` twin out of the backlog.
    # `Record...` is the first of the four whose twin is a **bare props label**
    # (`IJ_Props.txt:20`, `popup09`) rather than a class-backed row, which is why
    # `command-inventory.tsv:1273` had to borrow the menu bar's `props_key` for it.
    assert len(twins) == 4, twins
    four = [p for p, wrong, _ in collided if not wrong["path"].startswith("<popup> > ")]
    # **The four are gone with [#495](https://github.com/aseeber/PyFiji/issues/495)**, which
    # built `ij.plugin.frame.Editor` and ran all four rows out of the backlog. They were the
    # only members of this list whose wrong row came from a *menu* rather than from a popup —
    # `Help ▸ Examples ▸ Java ▸ Plugin*`, four labels the inventory resolved to the same class
    # and argument as the `Plugins ▸ New ` rows, which is why the assertion below could say
    # they *agreed*. So the whole non-popup half of #165's population is discharged by rows
    # running, and what is left is the five `<popup>` twins and nothing else.
    #
    # The defect is not fixed and is not claimed to be: the inventory still makes #169's
    # mistake, and this list has simply run out of backlog rows to show it on. Asserted as an
    # empty list rather than deleted, so a fifth non-popup collision arriving later fails here
    # with the sentence that explains what it is.
    assert four == [], (
        "the four that agreed because the inventory made the same mistake — see #169 — "
        "left the backlog with #495, and nothing has replaced them")
    # The split, asserted both ways. A twin is one command at two paths and agrees on every
    # column the pane reads; one of the four is an `addExample` row wearing another row's
    # entry, and `kind_of` is where that now shows.
    for path, wrong, right in collided:
        same = command_survey.kind_of(wrong) == command_survey.kind_of(right)
        assert same == (path in twins), path
        if not same:
            assert command_survey.kind_of(wrong) == "no command-table entry"
            assert command_survey.sends(wrong) != wrong["label"]
            assert command_survey.sends(right) == right["label"]


def test_one_ij1_class_still_spans_more_groups_than_any_other(app):
    """Why the submenu cannot be the only ticket unit, measured rather than argued.

    ADR 0014 chose *one submenu at one tier* and `pane_tier` already shows the converse — 21
    classes span more than one tier. This is the third fact, and it is the one that decides
    whether a group is a **ticket**: `ij.plugin.SimpleCommands` backed 24 backlog rows scattered
    across 14 groups, so a ticket that took the biggest group would transcribe a fraction of one
    file and leave thirteen groups holding the rest.
    [#147](https://github.com/aseeber/PyFiji/issues/147) was that class as its own ticket.

    **This test was called `..._spans_fourteen_of_the_groups` and #147 landed**, which is the
    cheapest possible demonstration of the thirty-second caution: a count in a *name* cannot be
    read off anything, so it goes stale silently and a grep for the old number finds a test that
    asserts a different one. Renamed to the claim that survives — the hub is still the hub —
    with the figures where they can be checked.

    **And the class is still here after being built, which is the whole of the ninety-fourth
    caution.** 20 of its 24 rows refuse by naming a mechanism, and `command_survey.is_built`
    calls a refusal unbuilt, so they are the same rows in the same groups under a different
    bucket. Only the four that *run* left: 14 groups became 12 and 24 rows became 20. A class
    ticket delivers *one owned module*, not *one fewer ticket in the queue*.

    **And 20 became 16 with a ticket that touched neither the class nor its groups.**
    [#158](https://github.com/aseeber/PyFiji/issues/158) built `Desktop.open`, four
    `File ▸ Show Folder` rows ran, and this hub shrank by four without losing a group — the
    `File ▸ Show Folder @ invariant` group still holds the three rows whose folder
    `IJ.getDirectory` cannot name. So the two numbers here move independently, which is the
    argument for pinning both: a mechanism drains rows out of a class's groups and a class
    ticket drains classes out of the backlog's groups.

    The numbers are pinned and the *name* is asserted, because the two fail differently: a
    refactor that split the hub would move the count, and a class overtaking it is a finding
    about the backlog rather than a break here.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    spanned = collections.defaultdict(set)
    for row in backlog:
        spanned[row["klass"]].add((row["submenu"], row["tier"]))
    hub, groups = max(spanned.items(), key=lambda kv: len(kv[1]))
    assert hub == "ij.plugin.SimpleCommands"
    # 14 before #147, 12 after the four that run took two groups with them, and 13 since #185:
    # `URL...` went `invariant` -> `specimen-dependent` when `imagej.net` was briefly unreachable,
    # which gave `File > Import` a second tier and this hub a thirteenth group. A group earned by a
    # network outage, which is why `cell_reproducibility.tsv` exists.
    # **13 -> 11 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, and the hub loses two
    # groups by losing three rows: `Home`, `Image` and `temp` are the last three
    # `File > Show Folder` rows, and that submenu carried two tiers — `Home` is
    # `specimen-dependent` (its cell is the system clipboard another row left behind)
    # where the other two are `invariant`. So one submenu emptying takes two groups,
    # which is the inverse of #185's entry above: a tier split gave this hub a group
    # it had not earned, and a submenu emptying takes both halves of one.
    # **11 -> 10 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, one group, and
    # it is `Help > About Plugins @ invariant` -- `About This Submenu...` was that submenu's
    # only backlog row at that tier, so the row running empties the group. The hub stays the
    # hub by a smaller margin every ticket, which is what paying its mechanisms looks like.
    # **10 -> 7 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, three groups
    # against four rows, and it is the largest fall this hub has taken -- larger than #500's
    # two. `File > Import @ invariant` loses `Results... ` and `Table... `;
    # `Image > Transform` loses **both** its tiers, `Results to Image` at `invariant` and
    # `Image to Results` at `specimen-dependent`. Only the second of those three empties from
    # the backlog as a whole (`BACKLOG_GROUPS` 45 -> 44), which is this test's own distinction
    # measured on one commit: a mechanism drains rows out of a class's groups, and whether a
    # group then disappears is somebody else's rows' business.
    # **7 and unmoved by [#586](https://github.com/aseeber/PyFiji/issues/586)**, which took
    # a row out of this hub: `Image > Color @ invariant` still holds `Display LUTs`, so the
    # group survives its sibling leaving. That is this test's own distinction measured once
    # more — a mechanism drains rows out of a class's groups, and whether a group then
    # disappears is the other rows' business.
    # **7 -> 6 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, and this is the
    # opposite outcome to #586's on the *same* mechanism one submenu over:
    # `Image > Stacks @ specimen-dependent` was this hub's alone, so building
    # `Measure Stack...` took the group with the row. Two rows behind one name, two tickets
    # apart, and the group survived one and not the other — which is the distinction above
    # stated as an experiment rather than as a rule, because nothing about the mechanism or
    # the class differed between them. What differed is who else was in the submenu.
    #
    # `BACKLOG_GROUPS` does **not** fall with it, because `Image > Stacks @
    # specimen-dependent` still holds `Orthogonal Views` — a row of a *different* class. So
    # the group leaves this hub's set and stays in the backlog's, which is the cleanest
    # instance this test has had of its own two numbers moving independently.
    assert len(groups) == 6, "14 before #147; #185 put one back via URLOpener"
    # The hub is still the hub and by a wider margin than the fall suggests: seven groups
    # against `ij.plugin.Selection`'s 24 rows in fewer. Asserted above by name for that reason.
    # **16 -> 13 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, moving with
    # `MENU_GAPS` as the identity on the right says it must: the three
    # `File > Show Folder` rows left the gap table by running. The hub is still the
    # hub -- thirteen rows over eleven groups against the next class's handful -- so
    # what this ticket took from it is three rows and two groups, and `SimpleCommands`
    # has now been the backlog's widest class across six consecutive landings that
    # each made it narrower.
    # **13 -> 12 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, one row, still
    # moving with `MENU_GAPS` as the identity on the right requires: `About This Submenu...`
    # left the gap table by running. Seven consecutive landings have now each made the hub
    # narrower, and this is the first of the seven where the row left because the *sentence*
    # was wrong about its mechanism rather than because the mechanism was paid.
    # **12 -> 8 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, four rows and
    # the largest fall this hub has taken, still moving with `MENU_GAPS` as the identity on
    # the right requires. Eight consecutive landings have now each made the hub narrower, and
    # this is the first of the eight where the rows left in a *group*: `Results... `,
    # `Table... `, `Image to Results` and `Results to Image` were one `MENU_GAPS` line --
    # *a live ResultsTable and its window* -- and four statics of two classes under it.
    # **8 -> 7 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, one row, still
    # moving with `MENU_GAPS` as the identity on the right requires. **Nine consecutive
    # landings have each made the hub narrower** — and this is the first of the nine where
    # the row left because of a mechanism built for a *different class's* row: `Invert LUTs`
    # and `Plugins ▸ Macros ▸ Run...` both stop at `Macro_Runner.runMacro`, and only one of
    # them is this hub's. Eight of the nine took rows this class's own ticket was about.
    # **7 -> 6 with [#596](https://github.com/aseeber/PyFiji/issues/596)**, one row, still
    # moving with `MENU_GAPS` as the identity on the right requires. **Ten consecutive
    # landings have each made the hub narrower** — and this is the second of the ten where
    # the row left for a mechanism paid for another row of the same class, which is #586's
    # case repeated rather than a new one: `Invert LUTs` and `Measure Stack...` are both
    # `ij.jar:` macro rows of this hub, and the slice that freed the first named the second.
    assert sum(1 for r in backlog if r["klass"] == hub) == 6 == len(simple_commands.MENU_GAPS)
    # The other eighteen are registered and running, which is the half the backlog cannot
    # show -- asserted here so the pair of numbers above is a partition of the 24 and not a
    # shrinkage. Twelve of them predate #516; the identity has held through every one of the
    # ten landings.
    assert (sum(1 for r in backlog if r["klass"] == hub) + len(simple_commands.BUILT_LABELS)
            == 24)
    # And that the sharing is symmetric, which is what makes `shares_with` usable as a queue:
    # if A shares a class with B then B shares one with A, so a ticket reading either row of the
    # pair sees the other.
    computed = command_survey.backlog_groups(backlog)
    for key, g in computed.items():
        for other in g["shares_with"]:
            assert key in computed[other]["shares_with"], (key, other)
    # **And that it is not everything, which symmetry alone cannot say.** The mutation pass
    # found that `other != key and (klasses & klasses)` mutates to `or` — every group sharing
    # with every other — and symmetry survives it untouched, because "all pairs" is symmetric.
    # So the discriminating claims are one group that shares with **nothing** and one whose
    # partner is exactly one named group.
    assert computed[("File > Save As", "specimen-dependent")]["shares_with"] == [], (
        "the eleven `Writer` rows and four others are that submenu's alone at that tier")
    # ~~`("Process > Math", "specimen-dependent")` -> `[("Process > Math", "invariant")]`,
    # because `ImageMath` backed both tiers.~~ **Spent by
    # [#518](https://github.com/aseeber/PyFiji/issues/518)**, which built `NaN Background`
    # and emptied `Process > Math @ invariant` outright — so that group no longer exists and
    # the specimen's class now backs one group alone. This is #426's lesson on a second
    # instrument: *a reader's aid pinned to one site dies the first time somebody improves
    # that site*, and the replacement is chosen to be harder to spend **and** strictly
    # stronger.
    #
    # `File > New @ invariant` pairs with `Plugins > New  @ invariant` — a **cross-submenu**
    # partner, where the retired specimen's was the same submenu at the other tier. That
    # matters for what the assertion discriminates: a same-submenu pair survives a mutation
    # that computed sharing from the submenu name alone, and this one does not. The class
    # behind it is `ij.plugin.NewPlugin`, whose rows sit under two different top-level menus
    # by `IJ_Props.txt`'s own arrangement, so emptying it needs a landing in both places.
    assert (computed[("File > New", "invariant")]["shares_with"]
            == [("Plugins > New ", "invariant")]), (
        "`NewPlugin` backs rows under two different top-level menus")


#: The queue under the unit #142 measured and chose, and the split between its two kinds.
#: **#185's re-take moved these by one, and the cause is two classes changing tier span.** Of the
#: seven classes whose set of tiers moved, exactly two matter to the ticket unit: `HyperStackMaker`
#: **stopped** spanning (it held both tiers and now holds only `invariant`, because
#: `New Hyperstack...` corrected), and `URLOpener` **started** (`URL...` went
#: `invariant` -> `specimen-dependent` when `imagej.net` was unreachable). Spanning is what earns a
#: class ticket, so one left and one arrived; the queue is one shorter because
#: `ContrastAdjuster` also stopped owing a reference on any row. The other five moved a tier without
#: crossing the spanning boundary. Read the live figures off `--pane tickets`; these are pinned so
#: the movement is a finding.
#:
#: Pinned for the same reason `BACKLOG_GROUPS` is — the number was not going to be got right by
#: reading. #142's own body recommended `class × tier`, which computes to **96** tickets with 22
#: shared-class pairs still standing; the answer it argued *against* keeping computes to 77 with
#: **147**; and the rule below computes to 106 with none. Three of those four numbers were
#: invisible until something computed them.
#:
#: It moves when a row leaves the backlog, when a class stops spanning (because the rows either
#: side of it were built), or when a re-probe promotes a row to specimen-dependent and its class
#: earns a ticket it did not have. All three are deliberate edits.
#:
#: **106 → 104 with [#154](https://github.com/aseeber/PyFiji/issues/154), and both were class
#: tickets**: `ij.plugin.Thresholder` and `ij.plugin.filter.LutApplier` each earned one by
#: holding a specimen-dependent row, and both are gone because both rows run. Three rows, two
#: tickets — which is the third of the three ways this number moves, and the queue's own answer
#: to #146's *"one row, zero edges"*: the ticket that looked like one row was two classes.
#: **104 → 101 with [#151](https://github.com/aseeber/PyFiji/issues/151), and it is the *first*
#: of the three ways to fire on rows that were never built.** One class ticket goes
#: (`ij.plugin.Compiler` — `Compile and Run...` was its only backlog row once
#: `Edit ▸ Options ▸ Compiler...`'s group is read, so the class stops earning one) and two
#: submenu×tier tickets go with the two groups that emptied. The three rows left the backlog
#: without a line of transcription being written: two are the scope floor and one is ruled
#: `NoFaithfulForm`. So a ticket can now disappear because a row turned out not to be this map's
#: — which is a fourth way this number moves, and the reason to say so beside it.
#: **97 → 96 with [#165](https://github.com/aseeber/PyFiji/issues/165), and it is a fifth way:
#: a ticket nobody could have worked.** The one that went is the submenu ticket
#: `<roipopup> @ (no reference row)`, and `TICKETS_BY_CLASS` does not move — the three rows in
#: it gained the classes `ij.plugin.OverlayCommands` and `ij.plugin.Selection`, both of which
#: already earned a class ticket, so the rows joined work that was already queued. A queue line
#: reading *"three rows nobody has measured, class unknown"* was the join being wrong, and it
#: is the only line this queue has ever carried that no session could have picked up.
#: **96 → 95 with [#295](https://github.com/aseeber/PyFiji/issues/295), and it is the sixth
#: way this number moves and the first anybody planned for: a ticket that was worked.** The
#: five above are a ticket splitting, a class arriving, a group emptying, a row turning out
#: not to be this map's, and a queue line nobody could have picked up. This one is the queue
#: doing its job — `ij.plugin.Zoom @ all tiers` disappears because its eight rows run, and
#: `TICKETS_BY_CLASS` moves with it while `TICKETS_BY_SUBMENU` does not, which is the
#: signature that separates a class ticket being *finished* from a class ticket being
#: *rekeyed*.
#: **95 → 94 with [#304](https://github.com/aseeber/PyFiji/issues/304), the sixth way a second
#: time — and the second time is what makes it a signature rather than an anecdote.**
#: `ij.plugin.Clipboard @ all tiers` disappears, `TICKETS_BY_CLASS` moves 72 → 71 and
#: `TICKETS_BY_SUBMENU` stays at 23. **The submenu figure not moving is the load-bearing half
#: here and it was not obviously going to hold**: `BACKLOG_GROUPS` fell by one on this commit,
#: because `File > New @ specimen-dependent` emptied — so a group went and no submenu ticket went
#: with it. The reason is the queue's own precedence: both rows of that group were already
#: claimed by the class ticket, so the group never earned a line of its own to lose. A group and
#: a ticket are different objects and this is the first commit where the two counts disagree in
#: direction.
#:
#: The ticket disappears with **one row still in the backlog** — `Edit ▸ Paste`, `NeedsMechanism`
#: — which is not a contradiction and is worth stating because #295's entry above could be read
#: as saying a finished ticket is one whose rows all run. `tickets()` keys on the backlog rows a
#: class still *owes*, and a row waiting on a named mechanism is owed by that mechanism's ticket
#: rather than by this one. That is the mechanism queue's whole purpose and #290's four rows are
#: the precedent; what #304 adds is that it can take a class's line off the queue entirely.
#: **94, and 71 → 70 → and 23 → 24, with [#328](https://github.com/aseeber/PyFiji/issues/328)
#: — the total does not move and both halves do.** A seventh way, and the only one so far that
#: is invisible to the figure everybody reads. `ij.plugin.filter.RankFilters @ all tiers` is
#: gone, which is #295's sixth way: nine of its ten rows run. Its tenth does not, and that row
#: — `Process ▸ Noise ▸ Remove Outliers...`, invariant — is now the class's *only* backlog row,
#: so the class stops **spanning** (one row cannot sit in two `(submenu, tier)` groups) and
#: stops **measuring** (the row is invariant), which are `ticket_rule`'s two tests. The row is
#: therefore rekeyed under `Process ▸ Noise @ invariant`, a submenu ticket that did not exist
#: before.
#:
#: So a class ticket was finished *and* a submenu ticket was created by the same commit, and
#: `TICKETS` is the one number that cannot see it. #304's entry above says the submenu figure
#: not moving is the signature of a class ticket being finished rather than rekeyed; this is
#: the case that signature was waiting for — **a class ticket finished all but one row, and
#: the remainder rekeyed**. Read the two halves, never the total.
#: **94 → 93, and 70 → 69 with 23 → 24 held, with
#: [#303](https://github.com/aseeber/PyFiji/issues/303)** — the sixth way a third time, and the
#: cleanest instance of it yet. `ij.plugin.Animator @ all tiers` disappears because **all four**
#: of its rows run, so `TICKETS_BY_CLASS` falls and `TICKETS_BY_SUBMENU` does not move.
#:
#: That is #304's signature and #328's counter-case settled against each other. #304 said a
#: class ticket being *finished* shows up as the submenu figure holding still; #328 then
#: finished a class and created a submenu ticket on the same commit, because its one surviving
#: row had to be rekeyed. Here there is no survivor to rekey — the first class ticket to leave
#: this queue with **nothing** behind it since #295 — so the two halves move exactly as the
#: signature predicts, and this is the case that tells the two apart.
#:
#: `Image > Stacks @ invariant` was already a submenu ticket before this and still is: three of
#: `Animator`'s four rows sat in that group beside rows of other classes, and the group keeps
#: its line because those other rows are still owed. Only `Image > Stacks > Animation ` emptied
#: (see `BACKLOG_GROUPS`), and a group that was wholly a class ticket's never earned a line to
#: lose — #304's precedence rule, holding for a third commit.
#: **93 → 92 with [#306](https://github.com/aseeber/PyFiji/issues/306)** — the sixth way a
#: fourth time, and the first instance where the class ticket leaves with **more** rows behind
#: it than in front. `ij.plugin.Hotkeys @ all tiers` disappears with three of seven rows run and
#: four still in the backlog as `NeedsMechanism`; #304's `Edit ▸ Paste` is the precedent and this
#: is that shape at four rows rather than one.
#:
#: `Plugins ▸ Shortcuts @ invariant` was a submenu ticket before this and still is — it holds
#: `List Shortcuts`, whose class is `ij.plugin.CommandLister` and whose ticket is #338 — so the
#: submenu figure does not move either, and #304's signature reads correctly for a fourth time
#: while both of its halves stand still.
#: **92 → 91 with [#326](https://github.com/aseeber/PyFiji/issues/326)**, and the class half is
#: the only one that moves — `ij.plugin.WindowOrganizer @ all tiers` goes with all four rows
#: run and nothing behind it. Its rows were all in `Window`, a submenu with no other backlog
#: row at either tier, so unlike #303's and #306's this ticket empties a *class* line without
#: touching any submenu line, in either direction. That is the third distinct shape #304's
#: precedence rule has been read at, and the quietest.
#: **91 → 90 with [#351](https://github.com/aseeber/PyFiji/issues/351), and it is the *submenu*
#: half that moves** — 67 held and 24 → 23. A fifth shape: a whole ij1 class is transcribed and
#: **no class ticket is involved at any point**.
#:
#: `ij.plugin.filter.EDM` never had a class ticket: its four rows sit in one submenu at one
#: tier, so it neither spans nor measures and `ticket_key` files all four under
#: `Process ▸ Binary @ invariant`. That submenu ticket was those four rows and nothing else,
#: and building them empties it entire.
#:
#: **The class beside it in the same submenu is why the group does not go with the ticket.**
#: `ij.plugin.filter.Binary` spans — one `Process ▸ Binary` row invariant (`Options...`) and
#: seven specimen-dependent — so all eight are keyed under its own class ticket and always
#: were. `Options...` is therefore still in the *group* `Process ▸ Binary @ invariant`
#: (`BACKLOG_GROUPS` 64, unmoved, one row) while the *ticket* of that name is gone. Two rows of
#: two classes in one group at one tier, and the queue splits them by class while the groups
#: keep them together: this is the case that shows the two indexes are not the same list
#: differently sorted.
#:
#: **#304's signature is about which half moves, not about finishing**, and here the half that
#: moved belongs to no class at all. Read the two halves, never the total — a fourth time, and
#: the first from the submenu side.
#: **90 → 89 with [#353](https://github.com/aseeber/PyFiji/issues/353), and it is the *class*
#: half that moves** — 67 → 66 and 23 held, which is the mirror of the entry above it.
#:
#: `ij.plugin.Binner` backs one row in one submenu at one tier, so it does not span — but the
#: tier is specimen-dependent, so it **measures**, and `ticket_key`'s second clause files a
#: measuring class under its own ticket whatever its span. That is the whole reason #353 existed
#: as a class ticket at all, and emptying it takes the class key with it.
#:
#: **The submenu half does not move because the group survives without it.**
#: `Image ▸ Transform @ specimen-dependent` still holds `Transformer`'s four rows,
#: `StackReverser`, `Rotator` and `Translator`, so `BACKLOG_GROUPS` did not move. Read the
#: two halves, never the total — a fifth time, and the first from the class side since #325.
#: **#358 empties a whole ticket with one row**, so `TICKETS` and `TICKETS_BY_CLASS` move
#: together and `TICKETS_BY_SUBMENU` does not — `ij.plugin.ContrastEnhancer @ all tiers` was
#: a class ticket because it *measures*, and its group `Process @ specimen-dependent` keeps
#: four other rows on other classes. Read the two halves, never the total: a fifth time, and
#: the first where the class half moves alone.
#: **88 → 87 with [#372](https://github.com/aseeber/PyFiji/issues/372)**, 65 → 64 and 23 held,
#: which is the class half moving alone for the **second** time in a row — and this one is the
#: entry where a group goes *with* the ticket. `ij.plugin.LutLoader @ all tiers` was a class
#: ticket because it **spans** (`File ▸ Import` and `Image ▸ Lookup Tables`, `ticket_key`'s
#: first clause), and thirteen of its fourteen rows are the whole of
#: `Image ▸ Lookup Tables @ invariant` at this ADR 0017 tier — so `BACKLOG_GROUPS` goes 64 → 63
#: while `TICKETS_BY_SUBMENU` does not move at all.
#:
#: **That pair is only possible because of what a bare tree has in that submenu**, which is the
#: thing to read here rather than the numbers: with no install `Menus.addLuts` adds none of the
#: 36 `.lut` file rows (`docs/wayfinder/luts-listing.tsv`), so the group held exactly this
#: class's thirteen. With an install it would hold 36 more, every one of them still
#: `NeedsMechanism` on `Executer.loadLut`'s rung — so the *same ticket landing* empties a group
#: at one tier of ADR 0017 and leaves it 36 rows deep at the other. Read the two halves, never
#: the total; and read which tree the halves were counted on.
#:
#: **87 → 86 with [#365](https://github.com/aseeber/PyFiji/issues/365)**, 64 → 63 and 23 held —
#: the class half moving alone for the **third** consecutive time, and the first entry where
#: the ticket takes **two** groups with it. `ij.plugin.Converter @ all tiers` was a class
#: ticket for both of `ticket_key`'s clauses at once: it *spans*
#: (`Image ▸ Type @ invariant` and `Image ▸ Type @ specimen-dependent`) **and** it *measures*
#: (two specimen-dependent rows). Those two groups are entirely this one class's, so
#: `BACKLOG_GROUPS` goes 63 → 61 while `TICKETS_BY_SUBMENU` does not move at all — where #372
#: emptied one group and #358 emptied none.
#:
#: That is the unit doing exactly what #142 chose it for, and the counterfactual is worth
#: stating: as two submenu tickets these seven rows would have been split across
#: `Image ▸ Type @ invariant` and `Image ▸ Type @ specimen-dependent`, and neither could have
#: been resolved without the other — the five refusals and the two conversions are the same
#: dispatch in the same method, and five of them are refusals *because* the two specimens are
#: the ones they are. Read the two halves, never the total.
#: **86 → 85 with [#377](https://github.com/aseeber/PyFiji/issues/377)**, 63 → 62 and 23 held
#: — the class half moving alone for the **fourth** consecutive time, and `BACKLOG_GROUPS`
#: unmoved, which #353's and #358's entries also record. What is new here is *why*: those two
#: were in one group each and this class was in **two** and is the last class in neither.
#: `ij.plugin.Resizer @ all tiers` was a class ticket for both of `ticket_key`'s clauses,
#: like #365's: it *spans*
#: (`Image @ specimen-dependent` and `Image ▸ Adjust @ specimen-dependent`) **and** it
#: *measures*. But neither group was its alone — `Image @ specimen-dependent` still holds
#: `ij.plugin.Scaler`'s `Scale...` and `Image ▸ Adjust @ specimen-dependent` still holds
#: `ij.plugin.CanvasResizer`'s and `ij.plugin.frame.ContrastAdjuster`'s — so `BACKLOG_GROUPS`
#: does not move at all where #365's took two groups and #372's took one. (The package was
#: spelled `ij.plugin.` here until [#451](https://github.com/aseeber/PyFiji/issues/451), which
#: is that class's own ticket and is where the mis-spelling was read: the class is in
#: `ij.plugin.frame` and `command-inventory.tsv:293-295` has always said so.)
#:
#: That is the third distinct outcome this list has recorded for the same unit, and together
#: the three say what the class key buys: a class ticket empties two groups, one, or none
#: depending on **who else is in its submenus**, which is a fact about the menu and not about
#: the class. Read the two halves, never the total.
#: **85 → 84 with [#370](https://github.com/aseeber/PyFiji/issues/370)**, 62 → 61 and 23 held
#: — the class half moving alone again, and `BACKLOG_GROUPS` unmoved for #377's reason
#: exactly: `ij.plugin.HyperStackMaker` is in **two** groups and is the last class in
#: neither. `File ▸ New @ invariant` still holds `ij.plugin.NewPlugin`'s rows and
#: `Image ▸ Hyperstacks @ invariant` still holds `ij.plugin.HyperStackConverter`'s and
#: `ij.plugin.HyperStackReducer`'s, so two rows left the backlog and no group emptied.
#:
#: What this entry adds to #377's is the other clause. That ticket's class *spans* **and**
#: *measures*, so either clause of #142's rule would have claimed it; this one spans and does
#: **not** measure — both rows are invariant — so the spanning clause is the only thing
#: keeping the two of them in one ticket, and without it they would have been two rows in two
#: submenu tickets editing one file. That is the clause's own justification arriving as a
#: case rather than as an argument, and `test_both_clauses_of_the_ticket_rule_are_load_bearing`
#: is where it is asserted.
#: **84 → 83 with [#391](https://github.com/aseeber/PyFiji/issues/391)**, 61 → 60 and 23
#: held — the class half moving alone a third consecutive time, and `BACKLOG_GROUPS` unmoved
#: for #377's and #370's reason once more: `ij.plugin.StackReverser` is in two groups and is
#: the last class in neither.
#:
#: What this one adds is the **other** clause again, and on the opposite side from #370's.
#: That ticket's rows are both invariant, so only the spanning clause held them together;
#: these two are both specimen-dependent, so **both** clauses claim them and either alone
#: would give the same ticket — which is #377's combination rather than a third one. So the
#: three consecutive spanning classes are **two** combinations and not three, and the pair
#: that shares one (#377 and this) differs on something the rule does not read: `Resizer`'s
#: two rows take different arguments and these two take the same one.
#: **83 → 82 with [#393](https://github.com/aseeber/PyFiji/issues/393)**, 60 → 59 and 23
#: held — the class half moving alone a **fourth** consecutive time, and `BACKLOG_GROUPS`
#: unmoved for the same reason a fourth time: `ij.plugin.SubstackMaker` is in two groups and
#: is the last class in neither.
#:
#: What this one adds is that the two combinations the entry above counted have now each been
#: seen twice. `Make Substack...` and `Make Subset...` are **both invariant**, so only the
#: spanning clause holds them together — #370's combination, not #377's — and the pair that
#: shares it differs on the thing that made #370 worth writing down: there the two rows are
#: one class at one argument and the cells were read as identical off `command-effects.tsv`,
#: and here `cell-reproducibility.tsv:201`/`:212` give them **one** `run_one_digest`, so the
#: duplicate the rival queue cannot see is witnessed in a second JVM rather than in one.
#: **82 → 81 with [#406](https://github.com/aseeber/PyFiji/issues/406)**, and it is the
#: **submenu** half that moves — 59 held, 23 → 22 — which breaks a run of four consecutive
#: entries whose class half moved alone and is the first submenu-side fall this block has
#: recorded at all. Every *"`TICKETS_BY_SUBMENU` does not move"* above (#358's entry, #372's,
#: #377's, #370's, #391's, #393's) is a class ticket emptying; this is a submenu ticket
#: emptying, and the pair of facts around it is the interesting part:
#:
#: **`BACKLOG_GROUPS` holds at 61 while a submenu ticket disappears**, which looks like a
#: contradiction and is not. The group `Image > Adjust @ invariant` still holds two backlog
#: rows — but both of them key on their own *class*, because their classes span or measure,
#: and `Line Width... ` was the only row in that group keying on the submenu. So the group
#: and the submenu ticket are not the same set and this is the case that proves it: a group
#: can outlive the submenu ticket drawn over it, because #142's rule lifts a row out of its
#: submenu the moment its class earns a ticket of its own.
#:
#: **And the ticket that produced the move is not in this queue and never was.** #406's unit
#: is `ij.plugin.frame.PlugInFrame`, which backs no menu row anywhere, so the queue this
#: constant counts could not have raised it — #150's mechanism ranking did, off
#: `command_survey --pane mechanism`. Read with `BACKLOG_ROWS`' entry, that is the clearest
#: statement this file holds of what the two instruments are for: the row queue says *which
#: rows are left* and the mechanism queue says *what is in the way*, and a ticket can be third
#: on one while being invisible to the other.
#:
#: **81 → 80 with [#412](https://github.com/aseeber/PyFiji/issues/412), and this time the
#: class half moves and the submenu half does not** — the mirror of #406's entry above.
#: `ij.plugin.filter.Binary` earned a class ticket because it spans two tiers, so its nine
#: rows were lifted out of `Process > Binary`'s submenu tickets the moment #142's rule saw
#: them; discharging them therefore retires exactly one class ticket and leaves every submenu
#: ticket in the queue untouched. Read against #406's paragraph, the two entries between them
#: show both halves of this pair moving independently, which is what makes the split worth
#: pinning separately at all.
#:
#: **80 → 79 with [#352](https://github.com/aseeber/PyFiji/issues/352), and the ticket it
#: retired is not the ticket that was resolved.** #352's unit is `Process > FFT @ invariant`,
#: a *submenu* ticket over `FD Math...` and `Custom Filter...` — two rows in two classes,
#: neither of which backs enough rows to earn a class ticket. Both were discharged and that
#: ticket **survives**, because the submenu still holds `FFT Options...`. What went instead is
#: `ij.plugin.FFT`'s *class* ticket: that class spans five rows, so every backlog row of it was
#: lifted out of the submenu tickets by #142's rule, and paying `ij.process.FHT` left it with
#: one — too few to span, so `FFT Options...` fell back into the submenu ticket it had been
#: lifted out of and the class ticket vanished.
#:
#: So the class half moves and the submenu half does not, a *second* time and for a reason
#: unrelated to #412's: there a class ticket was retired by discharging its own nine rows, and
#: here one is retired by a class **ceasing to span**. That is the first time this pin has
#: moved without the rows underneath the retired ticket being the rows anybody built, and it is
#: the sharpest statement available of what the ticket unit is: a query over the backlog, not a
#: record of work. `docs/wayfinder/fft-invariant-rows.md` §6.
#:
#: **79 → 78 with [#337](https://github.com/aseeber/PyFiji/issues/337), and this time the
#: *submenu* half moves and the class half does not** — the mirror of both entries above,
#: which is what makes the pair of sub-pins worth keeping. `Image > Stacks @ invariant` held
#: exactly one backlog row, `Images to Stack`, and `ij.plugin.ImagesToStack` backs exactly
#: that row — too few to span, so the row was never lifted into a class ticket and the
#: submenu ticket empties with it.
#:
#: So the three most recent entries are one of each: a class ticket retired by its own rows
#: (#412), a class ticket retired by a class ceasing to span (#352), and a submenu ticket
#: retired by emptying (#337). Nothing here has yet retired a submenu ticket any other way,
#: because emptying is the only way one can go.
#:
#: **78 → 77 with [#433](https://github.com/aseeber/PyFiji/issues/433), the class half again
#: and by #412's route: a class ticket retired by discharging its own nine rows.** So the
#: four most recent entries are three routes and one repeat, and the repeat is the ordinary
#: one. What `ij.plugin.filter.Shadows` adds is the cleanest instance of #142's *spanning*
#: clause paying for itself: the nine rows are one submenu but **two tiers**, so without the
#: class rule they would have been two tickets over one class and one `convolve3x3`, and the
#: second would have had nothing left to do by the time the first landed.
#:
#: **77 → 76 with [#427](https://github.com/aseeber/PyFiji/issues/427), the class half a
#: third time by #412's route — and this is the entry the spanning clause was written for.**
#: `ij.plugin.filter.Filters`' six rows sit in **three** submenus at one tier, where
#: `Shadows`' nine sat in one submenu at two. So the two clauses of #142's rule are now each
#: demonstrated by a landing rather than by an argument: without the class rule these six
#: would have been three tickets over one class and one `filter(int)`, and two of the three
#: would have found the work already done.
#:
#: `TICKETS_BY_SUBMENU` does **not** move with it, which is the check that the six rows were
#: lifted out of the submenu tickets rather than emptying any: `Edit @ specimen-dependent`,
#: `Process @ specimen-dependent` and `Process > Noise @ specimen-dependent` all still hold
#: rows of other classes.
#:
#: > **THE THIRD OF THOSE KEYS IS NOW EMPTY AND `TICKETS_BY_SUBMENU` STILL DOES NOT MOVE, AS
#: > OF [#432](https://github.com/aseeber/PyFiji/issues/432).** The one row of one other
#: > class that `Process > Noise @ specimen-dependent` was holding is `Salt and Pepper`, and
#: > building it empties the key — `BACKLOG_GROUPS` falls for it. The submenu half of this
#: > pin does not, because that row had already been lifted into a **class** ticket by ADR
#: > 0014:141's reference rule, and a lifted row is still counted in its submenu's backlog
#: > *group*. The sentence above is kept as written: it was a true reading at #427, and what
#: > it turns out to have been checking is the group and not the ticket. See the #432 entry
#: > below `TICKETS`.
#: **76 → 75 with [#426](https://github.com/aseeber/PyFiji/issues/426), the class half
#: moving and the submenu half not**, which is the third instance of that split and the
#: plainest of the three. `ij.plugin.filter.Filler` spans `Edit` and `Analyze`, so #142's
#: rule lifted all five of its rows out of both submenu tickets into a class ticket of their
#: own; discharging the five retires that class ticket and touches no submenu ticket at all.
#:
#: Read against #352's entry — where a class ticket was retired by the class **ceasing to
#: span** rather than by its rows being built — this is the ordinary case the two unusual
#: ones are unusual against: the rows under the retired ticket are exactly the rows somebody
#: built. `BACKLOG_GROUPS` moving at the same time is a separate fact and a coincidence of
#: shape: a class ticket's rows can empty a submenu group without the submenu ticket going
#: with them, and here four of the five did.
#:
#: **75 → 74 with [#432](https://github.com/aseeber/PyFiji/issues/432), the class half a
#: fourth time and by a clause no entry here has yet retired a ticket through:
#: `ticket_rule`'s *measures*.** `ij.plugin.filter.SaltAndPepper` backs **one** row, so it
#: spans nothing and #142's spanning clause has no opinion about it; what lifted it into a
#: class ticket is ADR 0014:141 — a class holding a specimen-dependent row owes a
#: purpose-built reference, and the reference is per class. `command_survey.tickets` records
#: that as `why="measures"`, and the four entries above are all `why="spans"` or a submenu.
#:
#: So `TICKETS_BY_SUBMENU` does **not** move, and the reason is worth the sentence because
#: the obvious reading is the wrong one: `Process > Noise @ specimen-dependent` *does* empty
#: on this commit — `BACKLOG_GROUPS` falls 55 → 54 for exactly that — and the submenu half of
#: this pin stays at 21 anyway. **The backlog's groups and the ticket queue are two different
#: partitions of the same rows**, and a row lifted into a class ticket is still in its
#: submenu's group. Every entry above moves the two pins together and none of them says why
#: they are allowed to move apart; this is the landing where they do.
#:
#: Read against #427's entry three up, which named `Process > Noise @ specimen-dependent` as
#: one of three keys *still holding rows of other classes*: this is the row it was holding.
#:
#: **73 -> 72 and 52 -> 51 with [#392](https://github.com/aseeber/PyFiji/issues/392)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the third landing running — the same signature the
#: two entries above have, and three consecutive instances is what turns the sentence about
#: two partitions into something a reader can rely on.
#:
#: **72 -> 71 and 51 -> 50 with [#366](https://github.com/aseeber/PyFiji/issues/366)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **fourth** landing running. The signature is
#: now four deep and has never once broken, which is as close to a rule as a pin gets: a
#: class ticket lifted out by ADR 0014:141 moves `TICKETS` and `TICKETS_BY_CLASS` together
#: and leaves the submenu partition alone, because the row it retires was never in a submenu
#: ticket to begin with.
#:
#: **71 -> 70 and 50 -> 49 with [#411](https://github.com/aseeber/PyFiji/issues/411)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **fifth** landing running -- and this is the
#: first of the five that also moves `BACKLOG_GROUPS`, which is the distinction the
#: paragraph above `BACKLOG_GROUPS` spent three entries drawing. A class ticket always moves
#: these two and never that one; whether it moves the *group* pin depends on what else is
#: left in its submenu, and here nothing was.
#:
#: **70 -> 69 and 49 -> 48 with [#446](https://github.com/aseeber/PyFiji/issues/446)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **sixth** landing running. The signature holds
#: a sixth time, and this landing is the one that tests it hardest: four rows retired at once
#: rather than one, which is the first time the pin could have moved by more than a ticket's
#: worth and did not. It moves by one because the four rows were *one* class ticket —
#: which is ADR 0014:141's unit doing precisely what it was chosen for, and the reason
#: `BACKLOG_ROWS` fell by four while this fell by one.
#:
#: `BACKLOG_GROUPS` is **unmoved** here, against #411's entry directly above: `Image ▸
#: Transform @ specimen-dependent` still holds `Rotate... ` (`NeedsMechanism`, #431) and
#: `Translator` (`NotBuilt`, #447), so the group survives its biggest single loss. The
#: distinction that paragraph drew now has an instance on both sides.
#:
#: **69 -> 68 and 48 -> 47 with [#448](https://github.com/aseeber/PyFiji/issues/448)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **seventh** landing running, and
#: `BACKLOG_GROUPS` unmoved too. `Process ▸ Filters @ specimen-dependent` was emptied as a
#: *group* key by #328 long before this row was built, so retiring
#: `ij.plugin.filter.UnsharpMask` takes a class ticket out of the count and leaves both
#: partitions where they were. Seven deep and never broken.
#:
#: **68 -> 67 and 47 -> 46 with [#428](https://github.com/aseeber/PyFiji/issues/428)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **eighth** landing running. Eight deep, and this
#: one is the first where the surviving submenu group is the reason to look: `Analyze ▸ Tools @
#: specimen-dependent` loses `ij.plugin.filter.FractalBoxCounter` and keeps
#: `ij.plugin.filter.LineGraphAnalyzer` ([#429](https://github.com/aseeber/PyFiji/issues/429)),
#: `ij.plugin.XYCoordinates` (#408), `ij.plugin.ScaleBar` (#378), `ij.plugin.Grid` (#367) and
#: `ij.plugin.CalibrationBar` (#354) — so `BACKLOG_GROUPS` is unmoved for a reason the four
#: entries above could each only half state: the group is large, not merely non-empty.
#:
#: **67 -> 66 and 46 -> 45 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, with
#: `TICKETS_BY_SUBMENU` unmoved at 21 for the **ninth** landing running and `BACKLOG_GROUPS`
#: unmoved as well. Nine deep. `Process ▸ FFT @ specimen-dependent` loses
#: `ij.plugin.filter.FFTFilter` and keeps `ij.plugin.CircularRoiMaker`
#: ([#355](https://github.com/aseeber/PyFiji/issues/355)), so this is the entry above's case
#: with the group at its smallest survivable size: two rows in, one out, one left. Set beside
#: #428's *the group is large, not merely non-empty*, the pair now brackets the question — a
#: group of six losing one and a group of two losing one both leave `BACKLOG_GROUPS` alone, and
#: the next landing in this submenu is the one that will not.
#: **66 → 65 with [#368](https://github.com/aseeber/PyFiji/issues/368)**, `_BY_CLASS` 45 → 44
#: and `_BY_SUBMENU` unmoved at 21 a **tenth** consecutive time.
#: `Image ▸ Stacks ▸ Tools  @ specimen-dependent` keeps `StackCombiner`, `StackPlotter` and
#: `StackReducer`, so the group is three rows short of empty and the submenu unit cannot see
#: this landing at all — which is the entry above's bracket closing from the wide end: a group
#: of six lost one, a group of two lost one, and now a group of four has. Ten landings without
#: the submenu unit moving is not evidence it never will; it is evidence that the class unit is
#: the one doing the work, which is what #142 decided.
#: **65 → 64 with [#374](https://github.com/aseeber/PyFiji/issues/374)**, `_BY_CLASS` 44 → 43
#: and `_BY_SUBMENU` unmoved at 21 an **eleventh** consecutive time — on the largest group in
#: the backlog that a class ticket has yet emptied out of. `Image ▸ Stacks @
#: specimen-dependent` keeps seven rows behind six classes (`Orthogonal_Views`, `Projector`,
#: `SimpleCommands`, `Slicer`, `StackEditor`, `ZAxisProfiler`, `filter.StackLabeler`), so this
#: is the far end of the bracket the two entries above opened: a group of two lost one, a group
#: of four lost one, and now a group of **eight** has. Every size between and around has now
#: left `_BY_SUBMENU` alone, which is as close as this pin can come to saying that the submenu
#: unit is not the one the campaign is spending.
#: **64 → 63 with [#386](https://github.com/aseeber/PyFiji/issues/386)**, `_BY_CLASS` 43 → 42
#: and `_BY_SUBMENU` unmoved at 21 a **twelfth** consecutive time — on the same group the entry
#: above emptied a class out of. `Image ▸ Stacks @ specimen-dependent` loses `Slicer` and keeps
#: six rows behind five classes (`Orthogonal_Views`, `Projector`, `SimpleCommands`,
#: `StackEditor`, `ZAxisProfiler`, `filter.StackLabeler` — the sixth and seventh share
#: `SimpleCommands`), so the bracket the three entries above built is now a *second* draw on the
#: same group: eight became seven with #374 and seven becomes six here, and the submenu unit saw
#: neither. Two consecutive landings in one submenu is the shape that would move `_BY_SUBMENU`
#: if anything could, and it did not.
#: **63 → 62 with [#376](https://github.com/aseeber/PyFiji/issues/376)**, `_BY_CLASS` 42 → 41
#: and `_BY_SUBMENU` unmoved at 21 a **thirteenth** consecutive time — and a **third**
#: consecutive draw on the same group. `Image ▸ Stacks @ specimen-dependent` loses `Projector`
#: and keeps five rows behind four classes (`Orthogonal_Views`, `SimpleCommands`,
#: `StackEditor`, `ZAxisProfiler`, `filter.StackLabeler` — two of the five share
#: `SimpleCommands`). Eight became seven with #374, seven became six with #386, and six becomes
#: five here. If three landings in a row out of one submenu cannot move the submenu unit,
#: nothing the campaign is doing will, and the entry above's *"as close as this pin can come"*
#: has now been said three times by three different tickets.
#: **62 → 61 with [#387](https://github.com/aseeber/PyFiji/issues/387)**, `_BY_CLASS` 41 → 40
#: and `_BY_SUBMENU` unmoved at 21 a **fourteenth** consecutive time — and this one is *not*
#: another draw on `Image ▸ Stacks`. `Image ▸ Stacks ▸ Tools  @ specimen-dependent` loses
#: `StackCombiner` and keeps two rows behind two classes, `StackPlotter` and `StackReducer`.
#: The three entries above were three consecutive landings out of one submenu and said that if
#: *that* could not move the submenu unit nothing would; this is the control for it — a
#: different submenu, a group going from three rows to two rather than from six to five, and
#: the same two figures moving by one and none. So the reading is no longer about how often one
#: key is drawn down: `_BY_SUBMENU` counts tickets whose rows span a submenu and nothing else,
#: and fourteen landings have now failed to produce one.
#: **61 → 60 with [#429](https://github.com/aseeber/PyFiji/issues/429)**, `_BY_CLASS` 40 → 39
#: and `_BY_SUBMENU` unmoved at 21 a **fifteenth** consecutive time. `ticket_key` gives this
#: row a key of its own — the class holds a specimen-dependent row, so it is `measuring` and
#: keyed by class rather than by submenu — and a class-keyed ticket leaving the backlog can
#: only move `_BY_CLASS`. The entry above called fourteen failures to move `_BY_SUBMENU` a
#: settled reading; the fifteenth adds nothing to it and is recorded so the count is never
#: inferred from the streak.
#: **60 → 59 with [#390](https://github.com/aseeber/PyFiji/issues/390)**, `_BY_CLASS` 39 → 38
#: and `_BY_SUBMENU` unmoved at 21 a **sixteenth** consecutive time — and it is #387's control
#: drawn down one further. `Image ▸ Stacks ▸ Tools  @ specimen-dependent` loses `StackReducer`
#: and keeps **one** row behind **one** class, `StackPlotter`. #387's entry said the reading
#: was no longer about how often one key is drawn down; this is the same group going three →
#: two → one, which is the closest a submenu group can come to emptying without doing it, and
#: `BACKLOG_GROUPS` therefore holds at 52 as well. Two figures moving by one and two by none.
#: **59 → 58 with [#357](https://github.com/aseeber/PyFiji/issues/357)**, `_BY_CLASS` 38 → 37
#: and `_BY_SUBMENU` unmoved at 21 a **seventeenth** consecutive time — and this one is the
#: first of the seventeen whose group is **not** drawn down at all. `ij.plugin.CompositeConverter`
#: is `measuring` and holds one row, so the ticket is keyed by class and leaving costs
#: `_BY_CLASS` one; `Image ▸ Color @ specimen-dependent` keeps rows behind other classes, so
#: `BACKLOG_GROUPS` holds at 52 for a reason opposite to #390's. There the group went three →
#: two → one and held because one row was left; here the group was never this class's alone.
#: Two figures moving by one and two by none, a second landing running, and the two hold for
#: opposite causes — which is the argument for keeping four pins rather than deriving three
#: of them from the fourth.
#: **58 -> 55 with [#482](https://github.com/aseeber/PyFiji/issues/482)**, `_BY_CLASS`
#: 37 -> 34 and `_BY_SUBMENU` unmoved at 21 a **seventeenth** consecutive time. Three
#: class-keyed tickets left at once — `ij.plugin.filter.XYWriter`, `ij.plugin.filter.RoiWriter`
#: and `ij.plugin.MeasurementsWriter`, each a one-row class whose row now runs — while
#: `ij.plugin.filter.Writer` keeps its ticket for the ten arms that do not.
#:
#: The seventeenth unmoved `_BY_SUBMENU` is the sharpest of the seventeen: this landing
#: emptied four rows out of `File ▸ Save As`, which is the largest submenu group in the
#: backlog, and the count still did not move — because every one of those rows was keyed by
#: **class**. A submenu-keyed ticket needs rows whose classes are each too small to key on,
#: and a submenu full of one-class rows never produces one however many of them land.
#: **55 → 54 with [#378](https://github.com/aseeber/PyFiji/issues/378)**, `_BY_CLASS` 34 → 33
#: and `_BY_SUBMENU` unmoved at 21 an **eighteenth** consecutive time. `Analyze ▸ Tools
#: @ specimen-dependent` loses `ScaleBar` and keeps its other classes, so the submenu unit
#: does not move — the entry above's reading holding for a landing out of a *different*
#: submenu, and the class-keyed half behaving exactly as it says.
#:
#: What this one adds is the case the seventeenth entry could not supply. That one emptied
#: four rows out of the backlog's largest submenu group and moved nothing, and the reason
#: given was that all four were keyed by class. This landing retires **two** entries of
#: `MECHANISM_NAMES` and leaves all five rows that named them in the backlog — four re-filed
#: under `GridBagLayout's column-growth pass` and one under `ImagePlus.flatten` — so the
#: ticket unit does not notice a paid mechanism either, for a different reason again: a
#: re-filed row is still a row, and `ticket_key` reads the row's class and tier and never the
#: sentence. Eighteen consecutive is now evidence about `ticket_key` rather than about the
#: campaign, and this is the entry that says which.
#: **54 → 53 with [#371](https://github.com/aseeber/PyFiji/issues/371)**, `_BY_CLASS` 33 → 32
#: and `_BY_SUBMENU` unmoved at 21 a **nineteenth** consecutive time — and this one is the
#: first of the nineteen where the submenu key *also* emptied and still did not move the
#: figure. `Image ▸ Color @ specimen-dependent` loses its last row here, which takes
#: `BACKLOG_GROUPS` 52 → 51; the ticket unit does not notice, because that group was never a
#: ticket. `ticket_key` sends a class with a `spans` reading to the class unit, and
#: `ij.plugin.LUT_Editor` had one, so the row has been keyed by class for as long as it has
#: been in the backlog.
#:
#: Read against the entry above, that closes the question the seventeenth and eighteenth were
#: circling. Those two asked why a large submenu emptying moved nothing and answered *because
#: every row in it was keyed by class*; this is the same answer with the submenu emptied to
#: **zero** rather than merely drained, which is the strongest form the case comes in. The
#: two counts are not two views of one number — a submenu group can vanish without a ticket
#: vanishing, and a ticket can vanish without its submenu group noticing.
#: **53 -> 52 with [#495](https://github.com/aseeber/PyFiji/issues/495)**, `_BY_CLASS` 32 -> 31
#: and `_BY_SUBMENU` unmoved at 21 a **twentieth** consecutive time -- and this one is the
#: first of the twenty where a class left the queue with rows **still in it**. Seven rows of
#: `ij.plugin.NewPlugin` and `ij.plugin.Compiler` run; three of `NewPlugin`'s nine and one of
#: `Compiler`'s two do not, so neither class empties. What empties is `ij.plugin.Compiler`'s
#: ticket alone: its remaining row, `Edit ▸ Options ▸ Compiler...`, has no `spans` reading, so
#: `ticket_key` sends it to its **submenu** rather than to the class -- and the submenu it
#: lands in already had a ticket.
#:
#: So a ticket can vanish because a class's *last class-keyed* row left, while the class keeps
#: a row. That is a fourth way this figure moves, and it is the inverse of the nineteenth
#: entry above: there a submenu emptied to zero and the ticket unit did not notice, here a
#: class kept a row and the ticket unit did.#: **52 -> 51 with [#502](https://github.com/aseeber/PyFiji/issues/502)**, `_BY_CLASS`
#: 31 -> 30 and `_BY_SUBMENU` unmoved at 21 a **twentieth** consecutive time -- and the one
#: class ticket that leaves does so by **dissolving** rather than by emptying, which is a
#: cause this block has not recorded.
#:
#: `ij.plugin.filter.Printer` had two backlog rows at two tiers -- `Page Setup...` at
#: `invariant` and `Print...` at `(not measured)` -- and ADR 0014:141's spanning clause is
#: what keyed it by class. `Page Setup...` runs now, so the class has one row in one tier,
#: the clause stops applying, and `Print...` falls into the `File` submenu ticket that was
#: already there. No ticket was discharged: a row that still needs `java.awt.print.PrinterJob`
#: is in exactly the same state it was in, under a different key.
#:
#: Four rows left the backlog and only this one ticket moved, because the other three were
#: submenu-keyed already (`Process > FFT`, `Image > Hyperstacks`, `Edit > Options`), and
#: every one of those submenus keeps rows of other classes.
#: class kept a row and the ticket unit did.
#: **52 -> 51 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, `_BY_CLASS` 31 -> 30
#: and `_BY_SUBMENU` unmoved at 21 a **twenty-first** consecutive time. The ticket that
#: vanishes is `ij.plugin.StackEditor`'s, and it vanishes the ordinary way — its last backlog
#: row ran, so the class empties.
#:
#: What is worth the line is `ij.plugin.Commands`, which lost **two** rows and kept its ticket:
#: `Save`, `Revert`, `Quit`, `Put Behind [tab]` and `Startup Macros...` are still there. Read
#: against the twentieth entry above, the pair completes it: there a class kept a row and its
#: ticket vanished anyway, because the row it kept was submenu-keyed; here a class lost two
#: rows and kept its ticket, because the rows it kept are class-keyed. A ticket is a property
#: of *which* rows survive and never of how many, and this is the first landing to show both
#: halves of that in one commit.
#: **51 -> 50 and 30 -> 29 when #501 was merged with main.** Main (#499's window class) and
#: #501's branch each emptied one class ticket from the same 52, and git merged the two
#: identical `51` lines without a conflict, so the merge read one fall where there were two.
#: Re-derived on the merged tree.
#:
#: **50 -> 49 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, `_BY_CLASS` 29 -> 28
#: and `_BY_SUBMENU` unmoved at 21 a **twenty-second** consecutive time — and the class ticket
#: that goes does so by **dissolving**, which is `ij.plugin.filter.Printer`'s cause above
#: arriving a second time and is still the rarer of the two.
#:
#: `ij.plugin.filter.Analyzer` had three backlog rows across two submenus — `Measure` at
#: `Analyze` and at `<roipopup>`, and `Set Measurements...` at `Analyze` — so ADR 0014:141's
#: spanning clause keyed it by class. `Measure` runs now, the class is down to one row in one
#: submenu, the clause stops applying, and `Set Measurements...` falls into the
#: `Analyze @ invariant` ticket that was already there. **No ticket was discharged**: a row
#: that still needs `doSetDialog` transcribed is in exactly the state it was in, under a
#: different key — and the class is still in the backlog, which is the difference between this
#: cause and an emptying.
#:
#: **49 -> 47 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the two that
#: go are one of each kind -- the first time this unit has lost one of each on a single
#: commit, and the clearest statement the pair has that the two keys are not two spellings of
#: one thing.
#:
#: `ij.plugin.GelAnalyzer` **dissolves as a class ticket**: it had four backlog rows and all
#: four ran, so there is no row left to key. That is an *emptying* and not #508's dissolving
#: -- `ij.plugin.filter.Analyzer` lost the spanning clause and kept a row -- and the two
#: causes arriving one ticket apart is why `_BY_CLASS` is worth watching rather than
#: deriving.
#:
#: `Help > About Plugins @ invariant` **empties as a submenu ticket**: `About This Submenu...`
#: was its only row. So `_BY_CLASS` 28 -> 27 and `_BY_SUBMENU` 21 -> 20, and `_BY_SUBMENU`
#: moves for the first time in **twenty-three** landings. The thing that moved it is not a
#: bigger ticket than the twenty-two that did not; it is the first one whose rows were the
#: whole of a submenu's backlog at a tier.
#:
#: `Image > Stacks > Tools  @ invariant` does **not** empty a ticket, because
#: `ij.plugin.StackInserter` keyed by class was already a one-row ticket that this landing
#: discharges into nothing -- the submenu keeps no row either. Both of its halves leave with
#: one of the two above rather than making a third.
#: **47 -> 46 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and `_BY_CLASS`
#: 27 -> 26 against `_BY_SUBMENU` **unmoved at 20 for the twenty-fourth landing running**.
#: The ticket that goes is `('class', 'ij.plugin.XYCoordinates')`, which *dissolves* rather
#: than empties -- the class had one backlog row and now has none.
#:
#: `ij.plugin.SimpleCommands` keeps its class ticket through four rows landing, which is the
#: pair worth reading beside it: one class loses its only row and one loses a third of
#: twelve, on the same commit, and only the first moves this count. The unit is the class and
#: not the work, which is #142's whole claim and the first time one commit has shown both
#: sides of it.
#: **46 -> 45 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, and this time it
#: is `_BY_SUBMENU` that moves — 20 -> 19, its **second** movement in twenty-five landings —
#: while `_BY_CLASS` holds at 26. Two rows left the backlog and they were in two different
#: ticket keys: `Image > Properties...` out of `Image @ invariant`, which keeps `Show
#: Info...`, and `Edit > Selection > Enlarge...` out of `Edit > Selection @ invariant`,
#: which had **nothing else**.
#:
#: **And `BACKLOG_GROUPS` does not move with it**, which is the pair this ledger has been
#: waiting for. #482's entry above said a submenu ticket empties when *"its rows were the
#: whole of a submenu's backlog at a tier"*; here the submenu's backlog at that tier is
#: twenty-one rows and twenty of them are `ij.plugin.Selection`, which `ticket_key` sends to
#: its own class key because the class is in `spanning`. So the **group** survives on rows
#: the **ticket** never contained. A reader taking `BACKLOG_GROUPS` as an upper bound on
#: `TICKETS_BY_SUBMENU` would be right about the number and wrong about why, and this is the
#: first landing where the two come apart in that direction.
#:
#: **45 -> 44 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, and this time the
#: two do *not* come apart: `Edit > Paste` was the only backlog row of `Edit @ invariant` and
#: `ij.plugin.Clipboard` is not in `spanning`, so the group, the submenu ticket and the
#: backlog row all go together. Read against the entry above, the pair now has a specimen of
#: each answer — one landing where a group outlived its ticket and one where neither did —
#: and what separates them is whether the departing row's class is `spanning`, which is the
#: only thing `ticket_key` consults.
#: **44 -> 43 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, `_BY_SUBMENU`
#: 18 -> 17 and `_BY_CLASS` unmoved at 26 — the #527 shape again, with the two rows that left
#: landing on **opposite sides of it**. `File > Save As > Text...` was the only backlog row of
#: `File > Save As @ invariant` and `ij.plugin.TextWriter` is not in `spanning`, so the group,
#: the submenu ticket and the row go together; `File > Import > Text File... ` sits in a
#: submenu ticket that keeps `ij.plugin.URLOpener`'s rows and moves nothing.
#:
#: **So one landing supplies both of the pair's answers**, where the two entries above needed
#: two tickets to show them. The separator is still the only thing `ticket_key` consults —
#: whether the key has another row — and it is now on record that the same commit can produce
#: a dissolving key and a surviving one out of two rows in two submenus of one menu.
#:
#: **43 -> 42 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and the key that
#: empties is a **class** ticket on a class that keeps three backlog rows:
#: `('class', 'ij.plugin.OverlayCommands')`. That is not the emptying case this ledger keeps
#: recording — it is the *spanning* case. The class was keyed by class because its backlog
#: rows sat in more than one group; paying `Flatten` left the other three in one group, so
#: `ticket_key` re-keys them by submenu into a key that already existed. `TICKETS_BY_CLASS`
#: therefore falls and `TICKETS_BY_SUBMENU` **holds**, which no previous entry has produced:
#: a row leaving can move a class out of `spanning` and take its siblings' ticket with it.
#:
#: Every figure in this paragraph was **derived** by putting the row back — `MENU_GAPS`,
#: `MECHANISM_GAPS` and `COMMANDS` restored in memory and the window rebuilt — rather than
#: attributed, which #528's entry asks for and which this landing needed: the first draft of
#: this comment named the wrong tier and the wrong key.
#: **42/25/17 unmoved with [#537](https://github.com/aseeber/PyFiji/issues/537)**, three
#: rows out and not one key of either scheme. `ij.plugin.frame.RoiManager` leaves the class
#: keys because its one backlog row left, and `ij.plugin.OverlayCommands` does not, because
#: it keeps `Overlay Options...` — and neither departure empties a *ticket*, because
#: `RoiManager`'s row was in the same `Analyze > Tools @ invariant` submenu ticket as
#: `Curve Fitting...` and `Synchronize Windows`. Read beside #526's entry above, where one
#: row moved **two** keys: the rival schemes agree here for the first time in four landings
#: by both not moving.
#: **42/25/17 -> 41/24/17 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, and
#: the key that empties is a **class** ticket that empties completely:
#: `('class', 'ij.gui.RoiDefaultsDialog')`, whose two backlog rows were the whole of it.
#: Derived by putting the row back — `MECHANISM_GAPS` and `COMMANDS` restored in memory and
#: the backlog re-queried — which gives the class census `64 -> 63` with that one entry
#: going `2 -> 0`.
#:
#: **It was keyed by class for the reason #526's was, and it leaves for the opposite one.**
#: This class is *spanning*: its two rows are one label drawn at `Edit > Options` and at
#: `<roipopup>`, two different groups, so `ticket_key` could not key it by submenu. #526's
#: spanning class stopped spanning and its siblings' ticket moved into an existing submenu
#: key, so `TICKETS_BY_CLASS` fell and `TICKETS_BY_SUBMENU` held. Here `TICKETS_BY_CLASS`
#: falls and `TICKETS_BY_SUBMENU` holds **again**, by a different route: there was no
#: sibling to re-key, because a spanning class whose rows are one label has no rows left
#: when the label runs.
#:
#: So the rival schemes have now not separated since #508, and the two landings that came
#: closest are a spanning class that *shrank* and a spanning class that *vanished* — which
#: says the separation this ledger is waiting for needs a class that stops spanning while
#: keeping rows in **two** submenus that are each already keyed, and neither of these was
#: ever going to be it.
#: **41/24/17 -> 40/23/17 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, and it
#: is the entry above's shape a second consecutive time with the spanning clause taken out of
#: it: `('class', 'ij.plugin.Grid')` had **one** backlog row, `Analyze > Tools > Grid...`, and
#: it empties completely. `TICKETS_BY_SUBMENU` holds for a **third** consecutive landing, now
#: by three different routes — a class that stopped spanning (#526), a spanning class whose
#: rows were one label (#539), and a one-row class that was never spanning at all.
#:
#: **The `measures` clause is what made this a class key, and the span-only control is where
#: that shows.** `Grid` is not spanning — its one row sits at one path — so the `spans`-only
#: rule would have filed it under `Analyze > Tools @ specimen-dependent`, a submenu key that
#: has `LineGraphAnalyzer`, `XYCoordinates`, `ScaleBar` and `CalibrationBar` in it and is not
#: going anywhere. Hence `len(span_only)` does **not** move, 34 both sides, and the gap
#: assertion below falls 7 -> 6. That is the first entry in this ledger where the chosen rule
#: loses a key and the rival loses none *because the row was never shared*, rather than
#: because the rival re-keyed it — the opposite of #516's one-row class, which dissolved under
#: both.
#:
#: **Derived from the other side**, and said plainly because the entries above were derived by
#: restoring the row: these four figures are what `tickets()` and `backlog_rows()` answer in
#: the suite *after* the landing, read against pins each of which was itself derived before it.
#: That is sound for a single-row landing — one row left, so one key can have emptied — and it
#: would not be for a multi-row one, where a fall of one could be two keys emptying and one
#: appearing. The attribution to `('class', 'ij.plugin.Grid')` is not an inference: it is the
#: class-key census falling 24 -> 23 with the submenu census flat, and `Grid` having had
#: exactly one backlog row.
#:
#: **37 -> 36 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, by class 20
#: **unmoved** and by submenu 17 -> 16 — and this is the **multi-row landing the paragraph
#: directly above said could not be attributed by subtraction**, so it was not. The keys
#: were enumerated: `('submenu', 'Process > Noise', 'invariant')` empties, because
#: `Remove Outliers...` was its only backlog row and `ij.plugin.filter.RankFilters` backs
#: no other, so `tickets()` never keyed that class at all. `Gamma...` leaves
#: `('class', 'ij.plugin.filter.ImageMath')` standing on `Macro...`.
#:
#: **So a landing that frees two rows moved one key, and the two rows failed to move one
#: for opposite reasons** — one class had no second backlog row and was therefore never a
#: class key, the other had one and therefore survives as one. That is the first time this
#: ledger has had both halves of the spanning rule exercised on a single commit, and it is
#: why the attribution is a list rather than a difference.
#:
#: **36 -> 35 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, and it is the
#: first fall here that comes off the **class** half after four consecutive landings that
#: either held the pin or moved the submenu half. `ij.plugin.frame.ContrastAdjuster` backed
#: three backlog rows, which is more than one, so `tickets()` keyed it by class — and all
#: three left together, so the key goes with them: 20 by class -> **19**, 16 by submenu
#: unchanged.
#:
#: That is the clean case the three entries above kept failing to produce. #547's row was a
#: one-row class and was never a class key; #553's was a one-row class inside a five-deep
#: submenu key; #556's two rows were one class with one backlog row and one class with two,
#: and only the submenu moved. Here a class key exists, empties and leaves, and the submenu
#: census does not notice, because those two rows were never in a submenu ticket to begin
#: with: `tickets()` keys a row by class whenever its class has more than one backlog row,
#: so a three-row class is one class ticket and contributes **nothing** to the submenu half
#: at either tier. Derived (`Counter(k[0] for k in tickets(backlog))` reads
#: `{'class': 19, 'submenu': 16}`) rather than subtracted, which the entry above asks for.
#:
#: **35 -> 34 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, off the **class**
#: half a second consecutive time: 19 -> **18** by class, 16 by submenu unchanged. And the
#: surprise is that it is the class half at all -- `ij.plugin.frame.ThresholdAdjuster` backs
#: exactly **one** menu row, which is the shape #547's and #553's entries above say is *never*
#: a class key.
#:
#: It is one here because `tickets()` keys on **backlog rows and not on menu rows**, and this
#: class had two: `Image > Adjust > Threshold...` and the `<roipopup>` drawing of the same
#: label. A one-row class with two *paths* is spanning, so the class key exists, and when the
#: label runs both paths leave together and the key goes with them. That is the distinction
#: #539's `ij.gui.RoiDefaultsDialog` entry made from the `span_only` side, and this is the
#: first time it has shown up in this pin -- so *"a one-row class was never a class key"* is
#: false as written, and the correct form is *"a class with one backlog **row**"*.
#: Derived (`Counter(k[0] for k in tickets(backlog))`) rather than subtracted.
#:
#: **34 -> 33 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, off the **class**
#: half a third consecutive time: 18 -> **17** by class, 16 by submenu unchanged. Derived
#: (`Counter(k[0] for k in tickets(backlog))`) rather than subtracted, over a landing that
#: moved **two** rows in two classes — and only one of the two is in this census at all.
#:
#: **And the third consecutive class-half fall finally separates the two rules this entry
#: has been conflating.** `ij.plugin.filter.Convolver` backs exactly one menu row and
#: exactly one backlog row, so neither *"a one-row class was never a class key"* (#547,
#: #553) nor #555's correction to *"a class with one backlog **row**"* explains it. The
#: deciding term is neither count: `ticket_rule` keys by class when the class is `spanning`
#: **or** `measuring`, and `measuring` is *"every class with a specimen-dependent backlog
#: row"*. `Convolve...` rewrites pixels, so its tier is `specimen-dependent`, so its class
#: was a ticket of its own from the day the row was measured. One row, one path, one class
#: key — and the reason is a **column of the reference**, not a count of anything in the
#: menu.
#:
#: The ticket's other row is the control and it is as clean as this census gets:
#: `ij.plugin.filter.Calibrator` also backs one menu row and one backlog row, its tier is
#: `invariant`, and it was therefore a *submenu* key — `Analyze @ invariant`, which held
#: three rows and keeps two. Two rows, two one-row classes, two different halves of this
#: pin, and the only thing that differs between them is whether the committed cell has a
#: digest in it.
#:
#: **33 -> 32 with [#563](https://github.com/aseeber/PyFiji/issues/563)** and
#: **32 -> 31 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, both off the
#: **class** half -- 17 -> 16 -> **15** by class, 16 by submenu unchanged across both.
#: Derived (`Counter(k[0] for k in tickets(backlog))`) rather than subtracted.
#:
#: `ij.plugin.filter.StackLabeler` is #562's `Convolver` reading a second time and it
#: makes the rule above stable: one menu row, one backlog row, and a class key anyway,
#: because `ticket_rule` keys by class when the class is `spanning` **or** `measuring`
#: and `measuring` is *every class with a specimen-dependent backlog row*. `Label...`
#: writes pixels on both specimens, so its tier is `specimen-dependent`, so its class was
#: a ticket of its own from the day the row was measured -- a **column of the reference**
#: deciding it, not a count of anything in the menu. Five consecutive class-half falls.
#:
#: **31 -> 30 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, a **sixth**
#: consecutive class-half fall: 15 -> 14 by class, 16 by submenu unchanged for the third
#: landing running. `ij.plugin.Histogram` backs one menu row and one backlog row and was a
#: class key anyway, for the reason the paragraph above gives -- `Analyze > Histogram`'s
#: cell is `specimen-dependent`, so the class is `measuring`, so `ticket_rule` keys it by
#: class whatever the submenu holds.
#:
#: **`Analyze` keeps every one of its `(submenu, tier)` keys**, which is why
#: `TICKETS_BY_SUBMENU` and `BACKLOG_GROUPS` are both flat. `Distribution...` is still a
#: backlog row at the same submenu and the same tier is still spelled by `Plot Profile`
#: and `Surface Plot...` -- so the menu this landing emptied a class out of is the one
#: menu where emptying a class costs no group at all.
#:
#: **30 -> 29 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, a **seventh**
#: consecutive class-half fall: 14 -> 13 by class, 16 by submenu unchanged for a fourth
#: landing running. `ij.plugin.Profiler` was a class key for the reason the two paragraphs
#: above give twice -- `Plot Profile`'s cell is `specimen-dependent`, so the class is
#: `measuring`, so `ticket_rule` keys it by class -- and this landing empties it.
#:
#: **And this is the first of the seven where `BACKLOG_GROUPS` falls with it.** Six
#: class-half falls in a row left the submenu half and the group count alone, because the
#: emptied class's key still held other rows; here `Analyze @ specimen-dependent` empties
#: on the same commit and `TICKETS_BY_SUBMENU` *still* does not move -- because the
#: submenu key that died was never a ticket of its own. `Profiler` had taken it by the
#: class clause. So the two halves of `ticket_rule` can lose a key each on one landing and
#: only one of them shows, which is the sharpest statement this pair of pins has made.
#:
#: **29 -> 28 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, off the **class**
#: half again (13 -> 12) with `TICKETS_BY_SUBMENU` flat at 16, which is a **seventh**
#: consecutive class-half fall. `ij.plugin.filter.ImageMath` empties: nineteen menu rows,
#: one class key, and the key dies when the last of the nineteen runs.
#:
#: Read against the six above it, this one is the plainest instance the ledger has and that
#: is its value. Those six each had a reason the class clause fired that was not obvious —
#: a one-row class keyed by `measuring`, a column of the reference deciding the key, a
#: submenu key dying invisibly alongside. Here the class clause fires because the class
#: really does span the backlog: nineteen rows in one submenu under one class, the largest
#: single-class group the backlog ever held, emptied by its last row.
#:
#: **28 -> 27 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, and it **ends the
#: streak**: this one is off the **submenu** half, 16 -> **15**, with `TICKETS_BY_CLASS` flat
#: at 12 for the first time in eight landings. Derived
#: (`Counter(k[0] for k in tickets(backlog))`) rather than subtracted.
#:
#: Seven consecutive class-half falls were each explained by the same clause —
#: `ticket_rule` keys by class when the class is `spanning` **or** `measuring`, and
#: `measuring` is *every class with a specimen-dependent backlog row*. That clause is silent
#: here for the plainest possible reason: `Stack to Hyperstack...`'s cell is **invariant**.
#: It moves one key of the whole snapshot, `undo=1>0`, with no digest in it — so
#: `ij.plugin.HyperStackConverter` was never `measuring`, its two rows never spanned two
#: submenus, and the row was a submenu-keyed ticket from the day it was measured.
#:
#: So #562's finding reads cleanly in the negative for the first time: *the deciding term is
#: a column of the reference*. Six entries above record it firing on one-row classes that
#: looked like submenu keys; this records it **not** firing on a one-row class that looked
#: like a class key, because what the class backs is a window swap rather than a pixel.
#: **27 -> 26 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, and the class half
#: resumes: 12 -> **11**, `TICKETS_BY_SUBMENU` flat at 15. One landing of the submenu half
#: between eight of the class half, which is #562's finding reading in the **positive** again
#: one ticket after the entry above read it in the negative.
#:
#: The two make the clause legible as a pair. `ij.plugin.HyperStackConverter`'s cell was
#: `invariant`, so `measuring` was silent and the row keyed by submenu;
#: `ij.plugin.StackPlotter`'s cell is `specimen-dependent` — `command-effects.tsv:203` is a
#: whole 696x405 image digest on both specimens — so `measuring` fires, the one-row class
#: takes a class key, and the key dies with its row. Same shape of class, same count of rows,
#: opposite halves, and the only term that differs is a column of the reference.
#:
#: **26 -> 25 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, class half again:
#: 11 -> **10**, `TICKETS_BY_SUBMENU` flat at 15. `ij.plugin.ZAxisProfiler` backs one row,
#: `command-effects.tsv:189` is a whole 696x405 image digest on both specimens so `measuring`
#: fires, and the key dies with the row — which is the entry directly above, same clause,
#: same shape of class, one ticket later.
#:
#: What the repetition is worth is the *control* the group count supplies beside it.
#: `BACKLOG_GROUPS` moved with #579's identical landing and **holds** at 29 here, because
#: `Image > Stacks @ specimen-dependent` still carries `Measure Stack...`. So on two
#: consecutive one-row, specimen-dependent, single-class landings the ticket pins move
#: identically and the group pin does not — which separates the two families cleanly: the
#: ticket keys are a property of the **class**, and the group key is a property of the
#: other rows in the submenu.
#: **25 -> 24 with [#588](https://github.com/aseeber/PyFiji/issues/588), and it is the
#: SUBMENU half for the first time in eight landings**: 15 -> **14**, `TICKETS_BY_CLASS`
#: flat at 10. The two entries above record a one-row, single-class landing killing the class
#: key twice in a row and leaving the submenu key alone; this is a one-row, single-class
#: landing doing the exact opposite, and the reason is `ticket_rule`'s two clauses rather
#: than anything about the row.
#:
#: `ij.plugin.frame.Fitter` backs one row, so it is not `spanning`; and
#: `command-effects.tsv:369`'s cell is `wins=Results|Curve Fitter` — one key, no digest, no
#: image term — so `measuring` does not fire either. A class in **neither** set never had a
#: class key: `Curve Fitting...` was filed under `('submenu', 'Analyze > Tools',
#: 'invariant')` all along, and that key held it alone.
#:
#: So *a one-row class always kills a class key* — the reading the #295 entry above settled
#: on — is true only of a class that **has** one, and what decides that is the cell rather
#: than the row count. #562's *the deciding term is a column of the reference* read from the
#: third side: #580 found the `measuring` clause silent on an invariant cell and the class
#: half flat, and here the same silence moves the other half instead.
#:
#: **27 -> 26 with [#579](https://github.com/aseeber/PyFiji/issues/579), 24 -> 23 with
#: [#589](https://github.com/aseeber/PyFiji/issues/589).** Derived
#: (`Counter(k[0] for k in tickets(backlog))`) rather than subtracted.
#: **14 -> 13 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, with
#: `TICKETS_BY_CLASS` flat at 10 -- the submenu half again, as at #580, and for the
#: reason a one-row class usually moves *both*: `ij.plugin.AboutBox` has one backlog
#: row and `Help` has one too, so the two keys coincide and `ticket_rule` files the
#: pair under the submenu. The class half cannot fall twice for one row.
#:
#: **FLAT AT 23 THROUGH [#596](https://github.com/aseeber/PyFiji/issues/596)**, which took a
#: backlog row out, and that is the first time in nine landings this count has not moved for
#: one. `ij.plugin.SimpleCommands` is in `spanning`, so every one of its rows keys to
#: `(class, SimpleCommands)` — **one ticket for twenty-five rows, and twenty-four of them
#: are still there**. So the chosen rule's queue is insensitive to a hub row by design, and
#: the two rivals paid six pairs and one pair for the same landing
#: (`test_the_unit_beats_the_three_it_was_chosen_over`). That is the clause doing what #142
#: added it for, seen for the first time from the side where it costs nothing: a spanning
#: class is one item of work until its last row lands, and the queue should not twitch at
#: each one.
#: **23 -> 22 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, off the
#: **submenu** half (13 -> 12) with the class half flat at 10 — the same arithmetic #593
#: recorded for `Fitter` and for the same reason: `ij.plugin.frame.Recorder` backs one row,
#: so it is not `spanning`, and its cell is one `wins` key with no digest so `measuring`
#: never fires. A class in neither set never had a class key, and a one-row class only kills
#: a class key when it has one. Two consecutive landings on one-row `PlugInFrame` classes
#: have now produced this shape, which is what makes it the rule rather than #593's accident.
TICKETS = 22
TICKETS_BY_CLASS = 10
TICKETS_BY_SUBMENU = 12


def test_the_ticket_unit_is_computed_and_holds_its_two_invariants(app):
    """#142's decision, asserted rather than described — and the invariants are the point.

    Tier 1, no install. The unit exists to buy exactly two properties, so those are what is
    asserted: **no ij1 class is split across two tickets** (ADR 0008's one-module-per-source-file
    means a split class is two tickets editing one file) and **no ticket owes two purpose-built
    references** (ADR 0014:141 — at the specimen-dependent tier a reference is per class).

    Both are pinned here as well as in `--pane tickets --check` because #141's lesson was that a
    claim nothing reads is not coverage: `is_built`'s docstring named a tuple no code read and
    eleven rows sat wrong behind it. A property stated in a docstring and asserted nowhere is the
    same shape.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    queue = command_survey.tickets(backlog)

    assert len(queue) == TICKETS
    kinds = collections.Counter(key[0] for key in queue)
    assert kinds[command_survey.TICKET_CLASS] == TICKETS_BY_CLASS
    assert kinds[command_survey.TICKET_SUBMENU] == TICKETS_BY_SUBMENU
    # The partition, keyed rather than counted — same argument as the groups' one above.
    assert sum(len(t["rows"]) for t in queue.values()) == len(backlog)
    assert ({r["path"] for r in backlog}
            == {r["path"] for t in queue.values() for r in t["rows"]})

    # Invariant one: no class in two tickets.
    by_class = collections.defaultdict(set)
    for key, ticket in queue.items():
        for klass in ticket["klasses"]:
            by_class[klass].add(key)
    split = {k: v for k, v in by_class.items() if len(v) > 1}
    assert split == {}, f"a class in two tickets is two tickets editing one module: {split}"

    # Invariant two: no ticket owes two purpose-built references.
    over = {command_survey.ticket_name(k): t["references"]
            for k, t in queue.items() if t["references"] > 1}
    assert over == {}, f"a ticket owing N references is N sessions, not one: {over}"

    # And that a class ticket really does carry every tier, which is the half of the rule that
    # `class × tier` got wrong.
    #
    # ~~`ij.plugin.Commands` holds rows at **three** — the strongest specimen available, since
    # a two-tier class would also pass a rule that dropped only one.~~ — **struck by
    # [#517](https://github.com/aseeber/PyFiji/issues/517)**, which built `File ▸ Save`:
    # that was `Commands`' only specimen-dependent backlog row, so the class now spans two,
    # and **no ticket in the backlog spans three at all**. The strongest specimen this
    # assertion can have has gone, and it went to a landing rather than to a weakening.
    #
    # So the shape is kept and the number is derived: the witness is the widest ticket there
    # is, named rather than hard-coded, and the three-tier case is asserted **absent** so that
    # the day one returns this line goes red and the witness can be strengthened again. A
    # pinned `== 2` would have passed quietly through that.
    widest = max(queue.values(), key=lambda t: len(t["tiers"]))
    assert len(widest["tiers"]) == 2, sorted(widest["tiers"])
    assert not [t for t in queue.values() if len(t["tiers"]) > 2], (
        "a ticket spans three tiers again; point this assertion at it, because a three-tier "
        "class is a stronger witness than any two-tier one")
    commands_ticket = queue[(command_survey.TICKET_CLASS, "ij.plugin.Commands")]
    assert len(commands_ticket["tiers"]) == 2, sorted(commands_ticket["tiers"])
    assert command_survey.SPECIMEN_DEPENDENT not in commands_ticket["tiers"], (
        "Save was the specimen-dependent one and it runs")
    # The rule's second half still has a two-tier witness that *includes* the tier
    # `Commands` lost, which is what keeps the clause from being tested only at the easy end.
    spanning = [k for k, t in queue.items()
                if command_survey.SPECIMEN_DEPENDENT in t["tiers"] and len(t["tiers"]) > 1]
    assert spanning, "no ticket spans the specimen-dependent tier and another"


def test_both_clauses_of_the_ticket_rule_are_load_bearing(app):
    """Each clause of #142's rule earns tickets the other does not — measured, not asserted.

    The rule is *spans more than one group* **or** *owes a reference*, and a two-clause rule
    invites exactly one bug: a clause that never fires. So this drops each in turn and checks
    the count moves, then names one class the dropped clause was the only reason for.

    Without `measures`, eleven tickets go back to owing between 2 and 8 references each — which
    is the finding that moved #142's answer from 75 tickets to 106 and is the whole reason the
    second clause exists.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    spanning, measuring = command_survey.ticket_rule(backlog)
    assert spanning and measuring

    def count(span, meas):
        keys = {command_survey.ticket_key(r, span, meas) for r in backlog}
        return len(keys)

    assert count(spanning, measuring) == TICKETS
    # Drop `measures`: back to the 75-ticket answer, and eleven tickets owe more than one
    # reference again. Both halves, because the count alone would survive a clause that moved
    # rows between tickets without changing how many there are.
    span_only = {command_survey.ticket_key(r, spanning, set()): None for r in backlog}
    # 75 until #154 took two classes out, both of which the `measures` clause was the *only*
    # reason for — neither `Thresholder` nor `LutApplier` spanned two groups; then 73 until
    # [#151](https://github.com/aseeber/PyFiji/issues/151) took three rows out of the backlog
    # without building any of them.
    #
    # **The gap between the two answers is 28, and the sentence here said 31 and "has never
    # moved" for one ticket after it moved.** 106/75, 104/73, 101/70 are all 31;
    # [#185](https://github.com/aseeber/PyFiji/issues/185) made it 97/69 and edited the number
    # below without editing the arithmetic beside it. So this is the *third* time this comment
    # has carried a stale subtraction — it already confessed to two — and the lesson is not to
    # write it more carefully but that a difference of two pinned constants should be computed
    # from them. `CONTEXT.md`'s thirty-second caution, three times in one comment.
    #
    # 69 → 68 with [#165](https://github.com/aseeber/PyFiji/issues/165), the same single
    # submenu ticket `TICKETS` lost, so the gap holds at 28 — which is the claim this pair is
    # asserted for: the clause is covering the same rows.
    #
    # 68 → 67 with [#295](https://github.com/aseeber/PyFiji/issues/295), and the gap holds at
    # 28 for the same reason from the other direction: `ij.plugin.Zoom` spans, so it was one
    # ticket under the `span_only` rule and one under the full rule, and finishing it takes
    # exactly one off each. A class the `measures` clause had been the only reason for would
    # have moved `TICKETS` and left this alone.
    #
    # 67 → 66 with [#304](https://github.com/aseeber/PyFiji/issues/304), gap still 28, and the
    # same signature a second time: `ij.plugin.Clipboard` spans `Edit` and `File > New`, so
    # `spans` alone earned it a ticket and finishing it takes one off both counts. Two
    # consecutive row tickets have now been spanning classes, which is what the generated queue
    # picks first and is therefore expected rather than lucky.
    #
    # 66 → 65 with [#303](https://github.com/aseeber/PyFiji/issues/303), gap still 28, and the
    # same signature a **third** time: `ij.plugin.Animator`'s four backlog rows span
    # `Image > Stacks` and `Image > Stacks > Animation `, all four invariant — so `spans` alone
    # is the clause that earned it a ticket, `measures` never applied, and finishing it takes
    # exactly one off both counts. Three consecutive class tickets have now been spanning
    # classes with the `measures` clause idle, so what this pair keeps demonstrating is that the
    # queue's own ranking picks the wide ones first and the second clause is still waiting to be
    # the sole reason for the ticket at the top.
    #
    # 65 → 64 with [#306](https://github.com/aseeber/PyFiji/issues/306), gap still 28, and the
    # same signature a **fourth** time — with the one detail that makes this instance say
    # something the other three could not. `ij.plugin.Hotkeys`' seven rows sit in **one**
    # submenu, `Plugins ▸ Shortcuts`, so it is not a spanning class by path at all; it spans by
    # *tier*, three specimen-dependent rows beside four invariant ones. `spans` reads
    # `(submenu, tier)` groups and not submenus, which is why it fired, and this is the first
    # class ticket in the queue that a submenu-keyed rule would never have raised.
    #
    # 64 → 63 with [#326](https://github.com/aseeber/PyFiji/issues/326), gap still 28, and the
    # same signature a **fifth** time — #306's detail again, in a class whose two tiers sit in
    # one submenu that has no other backlog class at either. `ij.plugin.WindowOrganizer` spans
    # by tier the way `Hotkeys` does: `Show All` and `Main Window [enter]` are invariant,
    # `Cascade` and `Tile` are specimen-dependent, and every one of them is in `Window`. So the
    # `measures` clause is idle for the fifth consecutive class ticket, and is still waiting to
    # be the sole reason for one.
    # 63 → 62 with [#351](https://github.com/aseeber/PyFiji/issues/351), gap still 28 — and the
    # signature is a **different** one, because neither clause ever fired on
    # `ij.plugin.filter.EDM` at all. Its four rows are one submenu at one tier, so `spans` is
    # false, `measures` is false, and the class never held a ticket of its own:
    # what disappears from both counts is the *submenu* ticket `Process ▸ Binary @ invariant`,
    # which both rules key identically. So the gap holds at 28 for the one reason the five
    # entries above could not demonstrate — a ticket the two rules agree about.
    #
    # The `measures` clause is therefore still waiting to be the sole reason for a ticket, and
    # is now six class tickets and one submenu ticket into that wait.
    #
    # **62 held and the gap moved: 28 → 27 with
    # [#353](https://github.com/aseeber/PyFiji/issues/353), and the wait is over.**
    # `ij.plugin.Binner` is one row in one submenu at one tier, so `spans` is false — and the
    # tier is specimen-dependent, so `measures` is true. It is the first finished ticket the
    # second clause was the **sole** reason for, which is what the seven entries above spent
    # their lines predicting and what the whole clause was added for. The signature is the one
    # none of them had: `TICKETS` falls and `span_only` does not, because under the `span_only`
    # rule this row was never a ticket of its own at all — it keyed to
    # `Image ▸ Transform @ specimen-dependent`, a group that still holds `Transformer`'s four
    # rows, `StackReverser`, `Rotator` and `Translator` and is therefore still there.
    #
    # So the pair is now a *measurement of the clause* rather than a demonstration that the two
    # rules cover the same rows: 27 is the number of tickets `spans` alone would not have
    # raised, and it has fallen by one because one of them is finished.
    # **THE WAIT IS OVER, and [#358](https://github.com/aseeber/PyFiji/issues/358) is what
    # ended it: gap 27 → 26, `span_only` unmoved at 62.** Six entries above this one say the
    # `measures` clause is still waiting to be the sole reason for a ticket. It was the sole
    # reason for `ij.plugin.ContrastEnhancer @ all tiers`: **one** row,
    # `Process ▸ Enhance Contrast...`, in one submenu at one tier — so `spans` is false in
    # both of its readings, by path and by tier, and there is nothing for it to be true of.
    # What gave that class a ticket of its own is that the row is specimen-dependent and
    # ADR 0014:141 makes the purpose-built reference **per class**.
    #
    # And the pair of counts is what shows it rather than the prose. Under the `spans`-only
    # rule that row would have been filed in the *submenu* ticket
    # `Process @ specimen-dependent`, which exists either way and keeps four other rows — so
    # discharging it takes one off `TICKETS` and **none** off `span_only`, which is the exact
    # signature none of the six could produce. #351's entry is its mirror image: a ticket both
    # rules agree about, moving both counts.
    #
    # So the two clauses are now each demonstrated as load-bearing on their own, which is what
    # this test claims in its name and what it could only half-assert for seven tickets.
    # **62 → 61 with [#372](https://github.com/aseeber/PyFiji/issues/372), gap held at 26**,
    # which is #351's signature rather than #353's or #358's: `ij.plugin.LutLoader` **spans**
    # — `File ▸ Import` and `Image ▸ Lookup Tables` — so the `spans`-only rule would have
    # raised the same ticket, and both counts fall together. Its `measures` clause is idle: all
    # fourteen rows are invariant, so the class owes no purpose-built reference at all, which
    # is why fourteen rows landed with no launch and no reference taken.
    #
    # Two consecutive entries have now been the `measures` clause alone and this one is
    # neither clause's exclusive doing, so the pair of counts is doing what it was added for:
    # 26 is the number of live tickets `spans` alone would not have raised, and it is unmoved
    # because this ticket is not one of them.
    #
    # **61 → 60 with [#365](https://github.com/aseeber/PyFiji/issues/365), gap held at 26**, the
    # same signature a second time running — and this is the entry where the two clauses are
    # *both* true of one class and neither is idle. `ij.plugin.Converter` **spans**
    # `Image ▸ Type` at both tiers, so the `spans`-only rule raises the same ticket; and it
    # **measures**, because `16-bit` and `RGB Color` are specimen-dependent, so ADR 0014:141's
    # per-class reference rule raises it too. #372's `measures` clause was idle (all fourteen
    # rows invariant); here five rows are invariant and two are not, in one submenu, which is
    # the only configuration that exercises both clauses at once. The gap is unmoved for the
    # same reason it was unmoved then: this ticket is not one the `spans` rule would have missed.
    # **60 → 59 with [#377](https://github.com/aseeber/PyFiji/issues/377), gap held at 26**, the
    # same signature a third time running, and the third class of which **both** clauses are
    # true. `ij.plugin.Resizer` **spans** (`Image` and `Image ▸ Adjust`), so the `spans`-only
    # rule raises the same ticket; and it **measures**, because both of its rows are
    # specimen-dependent. What separates it from #365's entry is where the span is: `Converter`
    # spanned two *tiers* of one submenu and this spans two *submenus* at one tier, which is
    # the configuration the `spans` clause was written for in the first place. The gap is
    # unmoved for the third time, and for the same reason: this is not a ticket the `spans`
    # rule would have missed.
    # **59 → 58 with [#370](https://github.com/aseeber/PyFiji/issues/370), gap held at 26**, the
    # same signature a fourth time running, and it is #372's shape rather than #365's or #377's:
    # `ij.plugin.HyperStackMaker` **spans** — `File ▸ New` and `Image ▸ Hyperstacks` — so the
    # `spans`-only rule raises the same ticket and both counts fall together, and its `measures`
    # clause is **idle**, both rows being invariant. What it adds to #372's entry, which is the
    # other idle-`measures` span, is the span's shape: fourteen rows to two and thirteen of
    # #372's in one submenu, against one row in each submenu here. A class can be spanning on a
    # single row per side, and that is the thinnest a `spans`-only ticket can be.
    # **58 → 57 with [#391](https://github.com/aseeber/PyFiji/issues/391), gap held at 26**,
    # the same signature a fifth time running, and it is #377's shape rather than #370's:
    # `ij.plugin.StackReverser` **spans** — `Image ▸ Stacks ▸ Tools ` and `Image ▸ Transform`
    # — so the `spans`-only rule raises the same ticket, and it **measures**, both of its rows
    # being specimen-dependent. What it adds is that #370's thinnest-possible shape -- one row
    # per submenu -- arrives a second time with **one argument across the pair**, which #370's
    # `HyperStackMaker` also has and #377's `Resizer` does not (`""` against `crop`). Two of
    # the five entries in this block are therefore a class spanning on a single row per side
    # *and* a single behaviour, which is where the `spans` clause stops being about the class's
    # size at all and is only about where the menu draws it.
    # **57 -> 56 with [#393](https://github.com/aseeber/PyFiji/issues/393), gap held at 26**,
    # the same signature a sixth time running, and it is #370's shape rather than #377's:
    # `ij.plugin.SubstackMaker` **spans** -- `Image > Stacks > Tools ` and
    # `Image > Hyperstacks` -- so the `spans`-only rule raises the same ticket, and its
    # `measures` clause is **idle**, both rows being invariant. Thinnest possible shape a
    # third time (one row per submenu, one argument across the pair), so three of the six
    # entries in this block are now a class spanning on a single row per side *and* a single
    # behaviour -- which makes that the block's ordinary case rather than its curiosity.
    # **56 -> 55 with [#406](https://github.com/aseeber/PyFiji/issues/406), gap held at 26**,
    # the same signature a **seventh** time running and the first that is not a spanning class
    # at all: `ij.plugin.frame.LineWidthAdjuster` backs one row, spans nothing and measures
    # nothing, so under both rules its row keys to `Image > Adjust @ invariant` and both
    # counts fall together because that submenu ticket empties. So the run of six identical
    # signatures was six spanning classes and the seventh is the null case -- which says the
    # signature is what a *discharged ticket* looks like rather than what a *spanning class*
    # looks like, and six entries in a row had left that ambiguous.
    # **55 -> 54 with [#412](https://github.com/aseeber/PyFiji/issues/412), gap held at 26**,
    # the same signature an **eighth** time running — and this one is the case the seventh's
    # note said was still ambiguous. `ij.plugin.filter.Binary` *is* a spanning class, so it is
    # not the null case #406 was; and it spans two **tiers inside one submenu**, so a rule
    # keyed on the submenu alone would have earned the same ticket by accident. Both counts
    # fall together because `Process > Binary`'s two groups empty on the same commit, which is
    # the shape #365's `Converter` had. Eight identical signatures over three different causes
    # is now the strongest statement this block can make that the signature belongs to
    # *discharging a ticket* rather than to any property of the class.
    # **54 -> 53 with [#352](https://github.com/aseeber/PyFiji/issues/352), gap held at 26**,
    # the same signature a **ninth** time running -- and this one breaks the causal pattern the
    # eighth's note had just finished describing. The other eight fell because a ticket was
    # *discharged*; this one falls because a class **stopped spanning**. `ij.plugin.FFT` had
    # five backlog rows and now has one, so it is no longer lifted out of the submenu tickets at
    # all, its class entry leaves `span_only` and its last row keys back to
    # `Process > FFT @ invariant` -- a ticket that was already there and stays there, which is
    # why the gap holds. So the signature is what a ticket *leaving the queue* looks like,
    # discharged or not, and nine entries have now been needed to say that precisely.
    # **53 -> 52 with [#337](https://github.com/aseeber/PyFiji/issues/337), gap held at 26**,
    # the same signature a **tenth** time -- and this one is the discharged case again rather
    # than the ninth's. `Image > Stacks @ invariant` is a one-row submenu ticket whose class
    # backs no other row, so it never spanned, it was never lifted, and answering the row
    # empties it. The gap holds because `span_only` and `TICKETS` fall together, which is what
    # the eight discharged entries above it all did; the ninth is still the only entry where
    # nothing was built.
    # **52 -> 51 with [#433](https://github.com/aseeber/PyFiji/issues/433), gap held at 26**,
    # the same signature an **eleventh** time, and the first of the eleven where the ticket
    # that leaves is a *spanning* one that was discharged. The tenth was a one-row submenu
    # ticket that never spanned and the ninth was a class that stopped spanning without
    # anything being built; this is a class that spanned two tiers, was lifted out of both
    # submenu tickets by #142's rule, and had every one of its nine rows answered. All three
    # routes produce the same signature — `span_only` and `TICKETS` fall by one together —
    # which is the point the ninth entry's note was reaching for and could not finish without
    # a discharged spanning ticket to compare against.
    # **51 -> 50 with [#427](https://github.com/aseeber/PyFiji/issues/427), gap held at 26**,
    # the same signature a **twelfth** time and the second discharged spanning ticket in a
    # row — so the eleventh's route is no longer a single instance. What this one adds is the
    # *other* way to span: `ij.plugin.filter.Shadows` spanned two tiers inside one submenu,
    # and `ij.plugin.filter.Filters` spans **three submenus at one tier**. Both clauses of
    # #142's rule have now earned a ticket that was built and retired, which is as much as
    # this block can say about why the unit is a class and not a submenu.
    # **26 -> 25 with [#392](https://github.com/aseeber/PyFiji/issues/392) — the first time in
    # eleven landings this gap has moved at all**, and the reason is the one case the ten
    # entries below could not produce. Every previous one-row class was the *last* row of its
    # submenu key, so building it emptied a ticket under both rules and the two counts fell
    # together. `ij.plugin.Stack_Statistics` is the last row of its class and **not** of
    # `Image > Stacks @ specimen-dependent`, which still holds `Reslice [/]...` and its
    # neighbours — so the chosen rule loses a ticket and the rival rule loses nothing.
    #
    # The gap is therefore not the invariant ten repetitions made it look like. What it counts
    # is tickets the `measures` clause raises that `spans` would not, and it falls by one every
    # time such a ticket is discharged without emptying its submenu key. Ten landings in a row
    # happened not to be that case; this one is, and the number is asserted rather than
    # computed-and-described for exactly this reason.
    #
    # **25 -> 24 with [#366](https://github.com/aseeber/PyFiji/issues/366), and it is the
    # entry above happening twice in a row.** `ij.plugin.GaussianBlur3D` backs one
    # specimen-dependent row and is not the last of `Process > Filters @
    # specimen-dependent`, which still holds `Convolve...`'s neighbours -- the same shape as
    # #392's, from a different submenu. Two consecutive instances of a case that took eleven
    # landings to appear once, so the sentence above is now describing a recurrence rather
    # than an exception, and the narrower rule it settled on is the one that held.
    #
    # **24 -> 23 with [#446](https://github.com/aseeber/PyFiji/issues/446), a third instance
    # of the same case and the one that shows what the gap is *not*.** `ij.plugin.filter.
    # Transformer` backs **four** specimen-dependent rows of one submenu and is not the last
    # of `Image > Transform @ specimen-dependent`, which still holds `Rotate... ` and
    # `Translator`. So `TICKETS` falls by one, `span_only` is unmoved at 46, and the gap falls
    # by one -- exactly as it would have for a single-row class. The gap counts *tickets* the
    # `measures` clause raises, never rows, and four rows retiring together is the cleanest
    # demonstration of that this pin has had: `BACKLOG_ROWS` moved by four in the same commit.
    #
    # **23 -> 22 with [#448](https://github.com/aseeber/PyFiji/issues/448), a fourth
    # instance of the same case, and it is `Process > Filters @ specimen-dependent` for the
    # *second* time.** #366 took `GaussianBlur3D` out of that key and left it standing;
    # `ij.plugin.filter.UnsharpMask` is one more specimen-dependent row of the same submenu
    # and is still not the last of it. So the pattern the two entries above described as a
    # recurrence has now recurred inside one submenu key, which is the strongest evidence
    # available that the gap is a property of the *rule* and not of any particular menu.
    #
    # **22 -> 21 with [#428](https://github.com/aseeber/PyFiji/issues/428), a fifth instance of
    # the same case, and the one with the most left standing behind it.**
    # `ij.plugin.filter.FractalBoxCounter` backs one specimen-dependent row of
    # `Analyze > Tools`, and that submenu key keeps **five** more —
    # `ij.plugin.filter.LineGraphAnalyzer`, `ij.plugin.XYCoordinates`, `ij.plugin.ScaleBar`,
    # `ij.plugin.Grid` and `ij.plugin.CalibrationBar`. The four entries above each took the
    # last or the second-to-last of their key; this one leaves the key at five, so the gap
    # falling by one is not evidence about how nearly empty a submenu was. It counts tickets
    # the `measures` clause raises, and one of them was discharged.
    #
    # **21 -> 20 with [#414](https://github.com/aseeber/PyFiji/issues/414), a sixth instance of
    # the same case, and it is the entry above from the other end.** `ij.plugin.filter.FFTFilter`
    # backs one specimen-dependent row of `Process > FFT`, and that submenu key keeps exactly
    # **one** — `ij.plugin.CircularRoiMaker`. #428 left five behind and said the gap is not
    # evidence about how nearly empty a submenu was; this one leaves one behind and the gap
    # falls by the same 1. Six instances now span every survivable size of the key they leave,
    # which is as close as this pin can come to saying the two numbers are independent.
    # **20 -> 19 with [#368](https://github.com/aseeber/PyFiji/issues/368), a seventh
    # instance**, and the first where the class discharged is one of *four* in its submenu key.
    # `Image > Stacks > Tools  @ specimen-dependent` keeps `StackCombiner`, `StackPlotter` and
    # `StackReducer`, so `span_only` does not move and the gap falls by 1 with the key three
    # rows from empty. The six before it sat at five, two, one and last; seven now cover the
    # whole range, and the reading each of them wrote down is the same: this gap counts
    # *tickets*, and how full the submenu key was is not one of its terms.
    # **19 -> 18 with [#374](https://github.com/aseeber/PyFiji/issues/374), an eighth
    # instance**, and it is the seventh's mirror: `ij.plugin.MontageMaker` is one of *seven*
    # classes under `Image > Stacks @ specimen-dependent`, the fullest key any of the eight has
    # left, and `span_only` is unmoved at 46 exactly as it was when the key had three left.
    # Eight instances now span a key that emptied, a key with one left, one with three and one
    # with seven, so the range is no longer evidence about anything — which is the reading
    # every one of them wrote down and which the eighth is the last one that can add to.
    # **18 -> 17 with [#386](https://github.com/aseeber/PyFiji/issues/386), a ninth instance**,
    # and the first to draw on a key **a previous instance already drew on**. `ij.plugin.Slicer`
    # is one of six classes left under `Image > Stacks @ specimen-dependent` after #374 took the
    # seventh, and `span_only` is unmoved at 46 for the ninth time running. The eighth entry said
    # the range was no longer evidence about anything; the ninth says the *repeat* is not either
    # — a key can be drawn down twice in two landings and this gap still falls by exactly 1 each
    # time, because its terms are tickets and nothing about the key is one of them.
    # **17 -> 16 with [#376](https://github.com/aseeber/PyFiji/issues/376), a tenth instance**,
    # and the second consecutive draw on the key the ninth drew on: `ij.plugin.Projector` is one
    # of five classes left under `Image > Stacks @ specimen-dependent` after #386 took the
    # sixth, and `span_only` is unmoved at 46 for the tenth time running. Three landings in a
    # row out of one submenu key, three falls of exactly 1, and `span_only` never once — the
    # ninth entry said the repeat was not evidence either, and the tenth is the one that had the
    # chance to contradict it.
    # **16 -> 15 with [#387](https://github.com/aseeber/PyFiji/issues/387), an eleventh
    # instance**, and it breaks the run of three: `ij.plugin.StackCombiner` is one of *three*
    # classes under `Image > Stacks > Tools  @ specimen-dependent` — the key the seventh
    # instance drew on and nobody has touched since — leaving `StackPlotter` and `StackReducer`,
    # and `span_only` is unmoved at 46 for the eleventh time running. So the eleven now cover a
    # key emptied, keys left with one, three, five and seven, three consecutive draws on one key
    # and a return to a key three landings old. Every one of them fell by exactly 1 and none of
    # them moved `span_only`, which is what a gap whose terms are tickets looks like.
    # **15 -> 14 with [#429](https://github.com/aseeber/PyFiji/issues/429), a twelfth
    # instance**, and it is the plainest of the twelve: `ij.plugin.filter.LineGraphAnalyzer`
    # holds one row and is keyed by class, so the ticket that leaves is a key nothing else
    # was under, and `span_only` is unmoved at 46 for the twelfth time running. Twelve
    # instances, twelve falls of exactly 1, `span_only` never once — and the eleventh entry's
    # list of shapes gains nothing from this one, which is the point of recording it rather
    # than of reading it.
    # **14 -> 13 with [#390](https://github.com/aseeber/PyFiji/issues/390), a thirteenth
    # instance**, and it is the eleventh's key drawn down again: `ij.plugin.StackReducer` is
    # the second of the three classes `Image > Stacks > Tools  @ specimen-dependent` held,
    # leaving `StackPlotter` alone, and `span_only` is unmoved at 46 for the thirteenth time
    # running. The eleventh entry called a return to a three-landings-old key one of the
    # shapes the eleven covered; this is a return to the *eleventh's own* key three landings
    # later, which adds a fourteenth way of being the same fall of exactly 1.
    # **13 -> 12 with [#357](https://github.com/aseeber/PyFiji/issues/357), a fourteenth
    # instance**, and `span_only` is unmoved at 46 for the fourteenth time running. It is the
    # twelfth's shape — `ij.plugin.CompositeConverter` holds one row and is keyed by class, so
    # the ticket that leaves is a key nothing else was under — with the one difference the
    # entries above have not had: the *submenu* key this row also sits in,
    # `Image > Color @ specimen-dependent`, is held by other classes and was never drawn down
    # at all. Thirteen of the fourteen took a row out of a group somebody was counting down;
    # this took one out of a group nobody is.
    # **12 -> 9 with [#482](https://github.com/aseeber/PyFiji/issues/482), a fifteenth
    # instance and the first that is not a fall of exactly 1.** Three class-keyed tickets
    # left together — one mechanism paid, four rows run, three of them the whole of a
    # one-row class — and `span_only` is unmoved at 46 for the fifteenth time running.
    #
    # Fourteen falls of one and then a fall of three, with `span_only` never once moving,
    # is the clearest reading this gap has produced: the number it measures is *tickets
    # keyed by something other than a submenu*, and a mechanism ticket discharges those in
    # batches where a row ticket discharges them one at a time. The shape the fourteen
    # entries above were each finding a new way to describe was never about the size of the
    # fall.
    # **9 -> 8 with [#378](https://github.com/aseeber/PyFiji/issues/378), a sixteenth
    # instance**, and it is the entry above read from the other side. That one fell by three
    # because a paid mechanism discharged three class-keyed tickets at once; this one pays
    # **two** mechanisms — `GenericDialog.addCheckboxGroup` and
    # `GenericDialog.enableYesNoCancel`, the first two names `MECHANISM_NAMES` has retired for
    # being built — and falls by exactly 1, because the five rows filed under them were
    # waiting on something else as well and every one is still in the backlog.
    # `ij.plugin.ScaleBar` leaves `Analyze > Tools @ specimen-dependent`, which keeps
    # `CalibrationBar`, `Grid`, `XYCoordinates` and `filter.LineGraphAnalyzer`, and
    # `span_only` is unmoved at 46 for the sixteenth time running.
    #
    # So the fifteenth entry's reading — *a mechanism ticket discharges these in batches where
    # a row ticket discharges them one at a time* — is the half-truth this one corrects. What
    # discharges a batch is a mechanism that was the **whole** of what its rows waited on, and
    # nothing but building it distinguishes that from a mechanism that was merely the first
    # thing they hit.
    # **8 -> 9 with [#502](https://github.com/aseeber/PyFiji/issues/502), and it is the
    # first time in seventeen entries that this gap has *risen*.** `TICKETS` falls by one
    # and `span_only` by **two**, which is the signature none of the sixteen above has:
    # every one of them had the two rules agreeing or the chosen one falling faster.
    #
    # What produced it is `ij.plugin.filter.Printer`. Its two backlog rows were
    # `File @ invariant` and `File @ (not measured)` -- two groups, so `spans` fired and
    # **both** rules keyed it by class. `Page Setup...` runs now, so the class has one row
    # in one group, `spans` stops firing, and under both rules the survivor falls through
    # to `File`. The chosen rule had a `File` submenu ticket already and so loses one line;
    # the `span_only` rule loses one there too **and** loses `Process > FFT @ invariant`,
    # which `FFT Options...` was the whole of.
    #
    # So the gap measures *tickets keyed by something other than a submenu*, and it rises
    # when a landing returns a class-keyed ticket's rows to a submenu key rather than
    # finishing them. Nothing was discharged here: `Print...` still needs
    # `java.awt.print.PrinterJob` and is in the backlog under a different key, which is
    # exactly the event the sixteenth entry above says nothing but building distinguishes.
    # **8 -> 7 with [#501](https://github.com/aseeber/PyFiji/issues/501), a seventeenth
    # instance**, and it is the sixteenth entry's correction confirmed rather than a new shape:
    # one mechanism paid, three rows run, and the gap falls by exactly **1** because only one
    # of the three took a whole class-keyed ticket with it — `ij.plugin.StackEditor`'s, whose
    # last backlog row was `Stack to Images`. `ij.plugin.Commands` loses two rows and keeps its
    # ticket, and `ij.plugin.HyperStackConverter` keeps both, so the batch the fifteenth entry
    # described does not happen here.
    #
    # What this adds is the case the pair above could not distinguish: #378 paid two mechanisms
    # that were *not* the whole of what their rows waited on and fell by one; this one pays a
    # mechanism that **was** the whole of it for two rows, was not for a third, and was not
    # even the right name for a fourth — and still falls by one, because the arithmetic is
    # about which classes empty and never about what the rows were waiting on. Three tickets'
    # worth of readings, one number, and the number is the least informative of the three.
    # **8 -> 7 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and it is the
    # **one-row-class** case this ledger has not recorded before: the gap falls by one because
    # `ij.plugin.XYCoordinates` had exactly one backlog row, so its class-keyed ticket
    # dissolves and the span-only key it would have had goes with it. `ij.plugin.
    # SimpleCommands` loses four rows on the same commit and keeps both its ticket and its
    # span, which is the entry above's arithmetic restated at its two extremes in one landing:
    # four rows off a hub move this number by nothing, and one row off a one-row class moves
    # it by one. The number is about which classes empty and never about how many rows ran.
    # **7 -> 6 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, and it is the
    # #516 entry above **inverted**. There a one-row class moved both schemes together,
    # because the class was its own ticket under either rule. `ij.plugin.Grid` is a one-row
    # class too and moves only the chosen rule: it is not spanning, so the `spans`-only key
    # files its row under `Analyze > Tools @ specimen-dependent`, a submenu key four other
    # classes still fill, and `len(span_only)` holds at 34 while `TICKETS` falls. So a
    # one-row class moves this gap when its row's span-only key **survives** it and does not
    # when that key dissolves too — which is the discrimination this subtraction exists for,
    # and #516's entry could not see it, because there the span-only key went with the row.
    # **5 -> 4 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, and it is the
    # #548 shape rather than the #516 one. `ij.plugin.SurfacePlotter` is a one-row class and
    # both rules keyed it the same way — the chosen rule by **class**, because its row is
    # specimen-dependent and `ticket_rule` keys every measuring class that way (#562's
    # correction), and the `spans`-only rule by **submenu**, under
    # `Analyze @ specimen-dependent`. That key survives the row, so `TICKETS` falls and
    # `len(span_only)` falls too, 29 -> 28 — and the gap moves because the two fell for
    # different reasons rather than because only one of them fell.
    #
    # The `measures` clause is **load-bearing here and nowhere in the last four entries**:
    # take it away and this class is not spanning, its row files under the submenu key, and
    # the chosen rule raises no ticket of its own. That is the clause buying something for
    # the second time since #526, by the shrinking route #562's entry called the only one
    # that ever says anything.
    # **4 -> 3 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, and it is
    # the entry above's **opposite**, on the submenu one over. `ij.plugin.filter
    # .StackLabeler` is also a one-row measuring class keyed by class under the chosen
    # rule and by submenu under the `spans`-only one -- but its submenu key is
    # `Image > Stacks @ specimen-dependent`, which other classes still fill, so
    # `len(span_only)` holds at **28** while `TICKETS` falls. That is #548's shape
    # rather than #563's, and the two landing back to back is what makes the
    # discrimination this subtraction exists for legible in one place: the same kind of
    # class, keyed the same two ways, moving the gap in opposite directions purely on
    # whether anything else was left under its submenu key.
    #
    # The `measures` clause is load-bearing here for the same reason it was there --
    # take it away and this class is not spanning, its row files under the submenu key,
    # and the chosen rule raises no ticket of its own -- but the clause **buys nothing**
    # on this commit, because the key it would have filed under survives either way.
    # **3 -> 2 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, and it is the
    # #571 entry directly above repeated on the **same** submenu key: `ij.plugin.Histogram`
    # is a one-row measuring class keyed by class under the chosen rule and by submenu
    # under the `spans`-only one, its submenu key is `Analyze @ specimen-dependent`, and
    # `Plot Profile` and `Surface Plot...` still fill it. So `len(span_only)` holds at
    # **28** for a second consecutive landing while `TICKETS` falls, and the gap shrinks
    # for the third commit running.
    #
    # **Two is where this subtraction stops being able to say anything**, and that is
    # written down now rather than discovered later: the gap is the number of tickets the
    # chosen rule raises that the `spans`-only rule does not, so at two the discrimination
    # rests on a pair and at one it rests on a single key. The `measures` clause has bought
    # something exactly twice since #526 (#563 and #562's own entry), and both times by the
    # shrinking route; a third consecutive landing that shrinks it without the clause buying
    # anything is evidence the clause is cheap, not that it is wrong.
    #
    # **The gap holds at 2 across [#578](https://github.com/aseeber/PyFiji/issues/578) and
    # [#580](https://github.com/aseeber/PyFiji/issues/580)**, `span_only` 27 -> 26 -> **25**,
    # so the horizon written down two entries up has not been reached. #578's is the familiar
    # shape — a measuring class keyed by class under the chosen rule, by submenu under the
    # other, and the submenu key dying too.
    #
    # #580's is the one this subtraction has never recorded: the class is **not measuring and
    # not spanning**, so *both* rules key its row by submenu, both lose the same key
    # (`Image > Hyperstacks @ invariant`), and the gap cannot move whatever happens. Every
    # entry above this one is about a class the `measures` clause lifted; this is the control
    # — a backlog row leaving without either clause having anything to say about it — and it
    # is what the thirteen *unmoved* readings of 46 were, stated once instead of counted.
    #
    # **2 -> 1 with [#587](https://github.com/aseeber/PyFiji/issues/587), which is the
    # horizon three entries up written down and then reached.** `span_only` holds at **24**
    # and `TICKETS` falls 26 -> 25: `ij.plugin.ZAxisProfiler` is a one-row measuring class
    # keyed by class under the chosen rule and by submenu under the rival, and its submenu
    # key `Image > Stacks @ specimen-dependent` survives it because `Measure Stack...` is
    # still there. #571's shape exactly, on the same submenu key, sixteen tickets later.
    #
    # **And at one key the subtraction is finally visible as the wrong instrument.** The
    # two rules do not differ by *one ticket*; they differ by **nine keys**, derived rather
    # than described:
    #
    #     only the chosen rule raises   ('class', 'ij.plugin.CalibrationBar')
    #                                   ('class', 'ij.plugin.Orthogonal_Views')
    #                                   ('class', 'ij.plugin.ScreenGrabber')
    #                                   ('class', 'ij.plugin.filter.AVI_Writer')
    #                                   ('class', 'ij.plugin.filter.Writer')
    #     only the rival raises         ('submenu', 'Analyze > Tools', 'specimen-dependent')
    #                                   ('submenu', 'File > Save As', 'specimen-dependent')
    #                                   ('submenu', 'Image > Stacks', 'specimen-dependent')
    #                                   ('submenu', 'Plugins > Utilities', 'specimen-dependent')
    #
    # Five against four, netting one. So the `measures` clause is lifting five classes out
    # of four submenu buckets on this commit and the figure asserted here says *one*, which
    # is what a difference of **cardinalities** can say about a difference of **sets**. The
    # entry three up predicted the number would stop discriminating and read that as the
    # clause running out of evidence; the symmetric difference says the opposite — the
    # clause is doing as much work as it ever did, and the subtraction stopped being able
    # to report it. The next landing to take one of those five will read `1 -> 0` and mean
    # nothing by it.
    assert TICKETS - len(span_only) == 1, "computed, because writing it down went stale twice"
    # **50 -> 49 with [#426](https://github.com/aseeber/PyFiji/issues/426), gap held at 26**,
    # the same signature a **ninth** time running, and it is the shape the eighth entry
    # called the ordinary one: `ij.plugin.filter.Filler` spans two submenus, so the
    # `spans`-only rule raises the same ticket the chosen rule does and the two fall
    # together. Its `measures` clause is **idle** — all five rows are specimen-dependent, so
    # a rule keyed on measuring alone would have raised this ticket too. Nine identical
    # signatures now, over four different causes, and the gap has not moved once.
    #
    # **49 -> 48 with [#432](https://github.com/aseeber/PyFiji/issues/432), gap held at 26,
    # and it is the first entry in this chain where the two rules raised *different tickets
    # for the row that left*.** `ij.plugin.filter.SaltAndPepper` backs one row, so the
    # `spans`-only rule leaves it in `Process > Noise @ specimen-dependent` — a submenu
    # ticket — while the chosen rule lifts it into a class ticket on the `measures` clause
    # alone. Building the row empties both, so both counts fall by one and the gap holds.
    #
    # That is the **inverse of the entry above**, where `measures` was idle because `spans`
    # had already raised the ticket; here `spans` is idle and `measures` is the whole reason
    # the ticket exists. Both clauses have now been seen carrying a discharged ticket alone,
    # and the gap of 26 has survived both — which is more than ten repetitions of one cause
    # could say.
    #
    # **48 -> 47 with [#379](https://github.com/aseeber/PyFiji/issues/379), gap held at 26 a
    # tenth time, and it is the entry above's shape exactly**: `ij.plugin.Scaler` backs one
    # row, so `spans` is idle and `measures` is the whole reason the ticket exists. Ten
    # identical signatures over four causes.
    #
    # What the tenth adds is the *other* half of the one-row case. #432's row was the last
    # in its submenu key, so the rival and the chosen rule lost the same line for the same
    # reason; this one is the last in `Image @ specimen-dependent`, and the rival loses that
    # key too. Two one-row classes, two submenu keys emptied, no gap movement either time —
    # which is the strongest evidence yet that the gap of 26 is about *spanning* classes and
    # that a one-row class cannot move it whatever else it does.
    #
    # **Unmoved at 47 by [#392](https://github.com/aseeber/PyFiji/issues/392), which is the
    # landing that broke the gap above.** `ij.plugin.Stack_Statistics` backs one row, so
    # `spans` is idle and `measures` raises the ticket — the same cause as the two entries
    # above — but its submenu key is **not** emptied by building it, because
    # `Image > Stacks @ specimen-dependent` still holds `Reslice [/]...` and the rest. So the
    # rival rule keeps its ticket and this pin does not move while `TICKETS` does.
    #
    # That is the case the two entries above could not distinguish, and the sentence they
    # ended on — *the strongest evidence yet that the gap of 26 is about spanning classes* —
    # was reading two instances of one half of the one-row case as the whole of it. Left
    # standing with this note under it, because a conclusion that overreached is worth more
    # where it was drawn.
    #
    # **47 -> 46 with [#411](https://github.com/aseeber/PyFiji/issues/411), gap held at 24,
    # and it is the case #392's note above says it could not distinguish, resolved.**
    # `ij.plugin.filter.BackgroundSubtracter` backs one row, so `spans` is idle and
    # `measures` raises the ticket -- the same cause as the three entries above -- and its
    # submenu key *is* emptied by building it, because `Process @ specimen-dependent` had
    # nothing else in it. So the rival loses its key too and both counts fall together. The
    # pair (#392 holds, #411 falls) is the two halves of the one-row case measured one
    # against the other, which is what the sentence *"a one-row class cannot move it
    # whatever else it does"* was reaching for and getting wrong: it cannot move the **gap**,
    # and whether it moves this pin is a fact about its submenu.
    #
    # **46 -> 45 with [#371](https://github.com/aseeber/PyFiji/issues/371), gap held at 24**,
    # and it is #411's case a second time with the submenu key emptied to **zero** rather than
    # drained: `ij.plugin.LUT_Editor` backs one row, so `spans` is idle and `measures` raises
    # the ticket, and `Image > Color @ specimen-dependent` had nothing else in it because #357
    # took `Make Composite` out of that key a landing earlier. Both counts fall together, the
    # gap does not move, and the rule #392's note repaired is unchanged: a one-row class cannot
    # move the gap, and whether it moves this pin is a fact about its submenu.
    #
    # **45 -> 44 with [#495](https://github.com/aseeber/PyFiji/issues/495), gap held at 24**,
    # and it is the one-row case a *third* time with a twist neither #411 nor #371 had: the
    # class that loses its ticket, `ij.plugin.Compiler`, **keeps a row**. Two rows, one runs,
    # and the one left has no `spans` reading -- so `ticket_key` sends it to its submenu, which
    # already had a ticket, and the class's own key empties while the class does not.
    #
    # `ij.plugin.NewPlugin` is the control beside it and it does not move this pin at all: six
    # of its nine rows run and three stay, so its class key is still occupied. One landing, two
    # classes, two opposite answers, and the difference is not how many rows ran -- it is
    # whether what stayed behind is keyed by the class.
    #
    # **44 -> 42 with [#502](https://github.com/aseeber/PyFiji/issues/502), gap 24 -> 25**,
    # and it is the first entry here that falls by **two** on one landing and the first that
    # moves the gap upward. Two keys empty under this rule: the class key
    # `ij.plugin.filter.Printer`, because `Page Setup...` running leaves one row in one
    # group and `spans` stops firing, and the submenu key
    # `('submenu', 'Process > FFT', 'invariant')`, which `FFT Options...` was the whole of.
    # The chosen rule loses only the first, because its `Process > FFT` key is the submenu
    # and the submenu keeps a specimen-dependent group.
    #
    # Read against the #495 entry above, the pair is this comment's own distinction with the
    # roles swapped: there a class kept a row and its key emptied anyway; here a class keeps
    # a row, its key empties, **and** an unrelated submenu key empties in the same landing
    # because a different class's only row in it ran. Nothing was discharged either time.
    #
    # **42 -> 41 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, one key, and it
    # is the `Printer` shape above for the third time: `ij.plugin.filter.Analyzer` stops
    # spanning when `Measure` runs, so the class key goes and `Set Measurements...` falls into
    # an `Analyze @ invariant` submenu key that already existed. The chosen rule falls by one
    # over the same event, so this clause buys **nothing** here — which is the honest reading
    # and the one the entries above keep setting up: the `spans`-only rule and the chosen rule
    # agree exactly when a dissolving class's survivors land in a key somebody else already
    # occupies.
    #
    # **41 -> 39 with [#509](https://github.com/aseeber/PyFiji/issues/509)**, two keys, and
    # here the `spans`-only rule and the chosen rule move by exactly the same two for the
    # first time in several entries -- `ij.plugin.GelAnalyzer` empties outright, which no rule
    # can key, and `Help > About Plugins @ invariant` empties outright, which no rule can key
    # either. **A landing that empties rather than dissolves is invisible to the question
    # these rivals disagree about**, and six rows landing produced two of them, so this entry
    # buys nothing and that is the finding: the rivals separate on *re-keying*, never on
    # emptying.
    #
    # **39 -> 38 with [#525](https://github.com/aseeber/PyFiji/issues/525)**, one key, against
    # a chosen rule that also falls by one — so this clause buys nothing again, for the
    # *emptying* reason the entry above names rather than the re-keying one. Two rows left and
    # only one of them touches either rule: `Image > Properties...` falls out of an
    # `Image @ invariant` key that `Show Info...` keeps, and
    # `Edit > Selection > Enlarge...` empties `Edit > Selection @ invariant` under **both**
    # rules at once, because `ij.plugin.RoiEnlarger` has one row and spans nothing. A class
    # that never spanned and never measured is invisible to the question these rivals
    # disagree about in the sharpest possible way: it was keyed by submenu under either.
    #
    # **38 -> 37 with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one key, against
    # a chosen rule that also falls by one — the *emptying* case a fourth time, and the
    # cleanest one this ledger has: `ij.plugin.Clipboard` had exactly one backlog row and
    # `Edit @ invariant` held exactly that row, so the key empties under both rules for the
    # same single reason and neither rule is asked anything. **Four consecutive entries have
    # now bought nothing**, which is itself worth reading: the rivals separate on re-keying,
    # and re-keying needs a `spanning` class to stop spanning while it still has rows —
    # a shape no landing has produced since #508.
    #
    # **37 -> 36 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, one key, against
    # a chosen rule that also falls by one — the *emptying* case a **fifth** time, and the
    # five-in-a-row is now long enough to be a statement about the backlog rather than about
    # the rules. `ij.plugin.TextWriter` had one backlog row and `File > Save As @ invariant`
    # held exactly that row; `ij.plugin.TextFileReader`'s one row sits in a key that survives.
    # Neither class is in `spanning`, so neither rule is asked anything, and the rivals'
    # separation condition — a `spanning` class losing a row while keeping others — has not
    # been met since #508, twenty landings ago.
    # **36 -> 35 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and this is
    # the separation condition the paragraph above says has not been met since #508: a
    # `spanning` class losing a row **while keeping others**. `ij.plugin.OverlayCommands`
    # keeps three backlog rows and leaves `spanning` anyway, because the row that went was
    # the only one in its group — so the rivals are asked something for the first time in
    # twenty-one landings, and they answer by re-keying the three survivors.
    #
    # **35 -> 34 with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one key, and it
    # is a `spanning` class **emptying** rather than shrinking: `ij.gui.RoiDefaultsDialog`'s
    # two backlog rows are one label drawn at `Edit > Options` and at `<roipopup>`, so it was
    # keyed by class under both rules and it leaves under both. The clause buys nothing, for
    # the *emptying* reason a sixth time — and this one adds the sub-case the five before it
    # could not: a class can be in `spanning` and still be invisible to the rivals, if the
    # rows it spans with are the same label. There is nothing to re-key when the last row
    # goes, so `spanning` membership on its own has never been the separation condition.
    #
    # **32 -> 31 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, one key, and
    # the rival moves **in step with the chosen rule** for the plainest possible reason:
    # the key that empties is `('submenu', 'Process > Noise', 'invariant')`, which is a
    # submenu key under *both* rules because `ij.plugin.filter.RankFilters` has one backlog
    # row and is spanning under neither. So the `measures` clause buys nothing here, for
    # the same reason it bought nothing at #549 — a one-row class is keyed by submenu
    # whatever the clause says. The landing's **other** freed row (`Gamma...`) moves
    # neither rule, because `ij.plugin.filter.ImageMath` keeps `Macro...`.
    #
    # **31 -> 30 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, one key for
    # **three** rows, and the clause buys nothing for a **seventh** time — by the *emptying*
    # route again, and this time from a class that is in `spanning`.
    # `ij.plugin.frame.ContrastAdjuster` has three backlog rows at two tiers of one submenu,
    # so both rules key it by class and both lose that key outright when all three go. It is
    # #539's sub-case with the special condition removed: there the class was invisible to
    # the rivals because its rows were the same label drawn twice, and here they are three
    # genuinely different labels and the rivals are *still* not separated, because what
    # separates them is a spanning class **shrinking** and this one empties. Six emptyings
    # and one shrinking (#526) since #508, and the shrinking is the only one that ever said
    # anything.
    #
    # **30 -> 29 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one key for one
    # label on two paths, and the clause buys nothing an **eighth** time — the *emptying*
    # route again and now in its smallest form. `ij.plugin.frame.ThresholdAdjuster` has one
    # menu row and **two** backlog rows (`Image > Adjust` and `<roipopup>`), so it is spanning
    # under both rules for the same reason #539's `RoiDefaultsDialog` was: the rows it spans
    # with are one label drawn twice. Seven emptyings and one shrinking now, and this one adds
    # the reading that the two sub-cases #539 and #554 bracket — same label twice, three
    # different labels — meet again here at *one* label twice, which is #539's exactly.
    #
    # **29 -> 28 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, one key for
    # two rows, and the clause **buys something for the first time since #526** — by the
    # *shrinking* route, which that entry called the only one that ever says anything.
    # `ij.plugin.filter.Convolver` has one backlog row and is in `spanning` under neither
    # rule, so `span_only` keyed it by **submenu** (`Process > Filters @ specimen-dependent`)
    # where the chosen rule keyed it by **class**, on the `measures` clause alone. Both
    # counts fall by one and they fall off *different keys*, which is the separation this
    # assertion exists to detect and which eight consecutive emptyings had hidden.
    #
    # The landing's other row is the control that makes it legible: `Calibrator` is keyed by
    # submenu under **both** rules (its tier is `invariant`), its key does not empty, and it
    # moves neither number. So one commit produced the clause's eighth no-op and its first
    # payoff since #526, from two rows that differ in nothing but a tier.
    #
    # **28 -> 27 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, one key for one
    # row, and the clause buys nothing a **ninth** time -- the *emptying* route, in the one
    # form the eight above have not had. `ij.plugin.Profiler` has one backlog row and is in
    # `spanning` under neither rule, so `span_only` keys it by **submenu**
    # (`Analyze @ specimen-dependent`) where the chosen rule keys it by **class** on the
    # `measures` clause -- which is #562's shape exactly. It is an emptying rather than a
    # payoff because **the submenu key empties too**: `Surface Plot...` left that key at
    # #563 and this row was the last one under it, so both rules lose a key and the
    # separation #562 detected is invisible here for want of a survivor.
    #
    # So the clause's payoff depends on something neither rule names: whether anybody else
    # is standing in the submenu when the class leaves. Nine no-ops and one payoff, and the
    # difference between the ninth and the one is one unrelated row.
    # **27 -> 26 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one key for
    # one row, and the clause buys nothing a **tenth** time -- by the *emptying* route
    # again, and this time with the survivor the ninth lacked. `ij.plugin.filter.ImageMath`
    # has one backlog row left and is not in `spanning`, so `span_only` keys it by submenu
    # (`Process @ specimen-dependent`) and the chosen rule keys it by class; both keys
    # empty, so both rules lose one and the separation is invisible again.
    #
    # Ten no-ops and one payoff. The entry above said *the difference between the ninth and
    # the one is one unrelated row*, and this is that sentence tested rather than restated:
    # `Process ▸ Math` has nineteen rows and not one of them is left in the backlog, so the
    # submenu key dies with the class key for the second landing running. A clause whose
    # payoff needs a survivor cannot pay on a landing that finishes a submenu.
    # **26 -> 25 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one key for one
    # row, and the clause buys nothing an **eleventh** time — by a route none of the ten
    # above took. Those ten were all cases where the chosen rule keyed the class and this one
    # keyed its submenu, and the separation was lost because the submenu key emptied too.
    # Here `ij.plugin.HyperStackConverter` is in neither `spanning` nor `measuring`, so
    # **both rules key the row by submenu** and there was never a separation to lose:
    # `Image > Hyperstacks @ invariant` is the one key, it is the key both rules hold, and it
    # empties.
    #
    # Eleven no-ops and one payoff. The useful distinction the eleventh adds is between *the
    # clause fired and the difference was invisible* — the ten above — and *the clause never
    # fired at all*, which is what an invariant one-row class is. A reader counting no-ops
    # would have put all eleven in one bucket.
    # **25 -> 24 with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one key for one
    # row, and the clause buys nothing a **twelfth** time — back in the first bucket the
    # eleventh entry above separated out. `ij.plugin.StackPlotter` is `measuring`, because
    # `command-effects.tsv:203` is a whole-image digest on both specimens, so the chosen rule
    # keys it by class and `span_only` keys it by submenu: the clause **fired**, and the
    # difference is invisible anyway because `Image > Stacks > Tools  @ specimen-dependent`
    # held this row and no other.
    #
    # Twelve no-ops and one payoff, and the two consecutive landings are the distinction the
    # eleventh entry drew: #580's clause never fired; this one's fired and had nothing to
    # separate. Both look identical in the number, which is the whole reason that entry is
    # written down rather than counted.
    # **24 -> 23 with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one key for
    # one row, and the clause buys nothing a **thirteenth** time — but this is a *third*
    # bucket, not either of the two the eleventh and twelfth entries separated.
    # `ij.plugin.frame.Fitter` is neither `spanning` (one row) nor `measuring` (the cell is
    # `wins=Results|Curve Fitter`, one key, no digest), so under the **chosen** rule it was
    # never a class key at all — the row was filed under `('submenu', 'Analyze > Tools',
    # 'invariant')`, which is exactly what `span_only` would have keyed it by. The clause
    # fired, found nothing to promote, and the two schemes were already agreeing before it
    # ran. Where #580's never fired and #579's fired over a class it promoted, this one
    # fired over a class it declined to promote.
    #
    # **23 -> 22 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, one key for one
    # row, and the clause buys nothing a **thirteenth** time — back in #580's bucket rather
    # than #579's. `ij.plugin.AboutBox` is `invariant` (`command-effects.tsv:425` is
    # identical on both specimens), so the chosen rule's `measuring` clause **never fires**
    # and the class is never a class key at all; both schemes key this row by submenu, and
    # `Help @ invariant` empties under either.
    #
    # Thirteen no-ops and one payoff. Three consecutive landings have now each been a
    # different one of the three ways the clause can fail to buy anything — #580's never
    # fired, #579's fired with nothing to separate, and this one could not fire because the
    # cell does not vary. The number is the same in all three.
    # **22 -> 21 with [#597](https://github.com/aseeber/PyFiji/issues/597)**, the
    # FOURTEENTH reading of this comparison and the first in four landings where `span_only`
    # moves at all. It moves for the dullest available reason -- `Plugins > Macros` had one
    # backlog row and that row ran -- so the clause is a no-op again: both rules lose the
    # same single key and the rule #142 chose beats this rival by the margin it already had.
    assert len(span_only) == 21
    owed = collections.defaultdict(set)
    for row in backlog:
        if row["tier"] == command_survey.SPECIMEN_DEPENDENT:
            owed[command_survey.ticket_key(row, spanning, set())].add(row["klass"])
    # Eleven until #185 re-took the effect reference: `ij.plugin.frame.ContrastAdjuster`'s three
    # rows all came out `invariant`, so the class stopped owing a reference at all and its ticket
    # left this count. Ten until #358.
    #
    # **Nine with [#358](https://github.com/aseeber/PyFiji/issues/358), and it is the same event
    # the gap above records, seen from the other side.** Under the `spans`-only rule
    # `('submenu', 'Process', 'specimen-dependent')` held exactly **two** classes —
    # `ij.plugin.ContrastEnhancer` and `ij.plugin.filter.BackgroundSubtracter` — and
    # discharging the first leaves the second alone, so the key stops owing more than one
    # reference. (`ij.plugin.filter.Filters` also has rows in `Process`, and it spans, so its
    # rows key to their own class ticket under this rule and were never in this group.)
    #
    # That is why the count and the gap move together here where they usually do not: this
    # group is the one place the `measures` clause was buying a *second* reference rather than
    # a first, and there was only ever one row on the other side of it.
    #
    # **9 -> 8 with [#448](https://github.com/aseeber/PyFiji/issues/448)**, and it is the
    # narrower of the two shapes this comment keeps distinguishing: a key that held exactly
    # two classes and now holds one. `('submenu', 'Process > Filters', 'specimen-dependent')`
    # held exactly two classes under the `spans`-only rule -- `ij.plugin.filter.UnsharpMask`
    # and `ij.plugin.filter.Convolver` -- and building the first leaves the key owing a
    # single reference. The key itself survives, which is why `len(span_only)` above is
    # unmoved at 46; only its *plurality* is gone. That is the same event as the gap's
    # `23 -> 22`, counted a third way.
    #
    # **And the class left behind is a `NeedsMechanism` row, which no earlier entry here can
    # say.** `Convolve...` refuses on a mechanism (`convolver.MENU_GAPS`) and is still in
    # `command_survey.BACKLOG`, so it still owes this key a reference it cannot be asked for
    # until the mechanism lands. Every pair this comment has resolved before was two
    # buildable classes; this one leaves a key whose single remaining owner is blocked, which
    # is the first time the `measures` clause has been reduced to a row nobody can discharge
    # by building it.
    #
    # **8 -> 7 with [#414](https://github.com/aseeber/PyFiji/issues/414)**, and it is #448's
    # shape repeated with the blocked class on the other foot.
    # `('submenu', 'Process > FFT', 'specimen-dependent')` held exactly two classes under the
    # `spans`-only rule -- `ij.plugin.filter.FFTFilter` and `ij.plugin.CircularRoiMaker` --
    # and building the first leaves the key owing a single reference. `len(span_only)` is
    # again unmoved at 46: the key survives, only its plurality is gone.
    #
    # The difference from #448's entry is what is left standing. There the survivor was a
    # `NeedsMechanism` row nobody can discharge by building it; here `Make Circular
    # Selection...` is plain `NotBuilt` with [#355](https://github.com/aseeber/PyFiji/issues/355)
    # already open on it, so the key's last reference is owed to a ticket somebody can take.
    # Two consecutive landings reducing a two-class key to one, and the pair is the first
    # evidence in this comment that *which* class survives is the fact worth recording rather
    # than the count.
    #
    # **7 -> 6 with [#390](https://github.com/aseeber/PyFiji/issues/390)**, and it is the
    # third consecutive landing of the narrower shape and the first whose survivor is neither
    # blocked nor already ticketed *in this comment's terms*.
    # `('submenu', 'Image > Stacks > Tools ', 'specimen-dependent')` held exactly two classes
    # under the `spans`-only rule -- `ij.plugin.StackPlotter` and `ij.plugin.StackReducer` --
    # and building the second leaves the key owing a single reference. `len(span_only)` is
    # unmoved again: the key survives, only its plurality is gone.
    #
    # What the third instance adds is a survivor of #414's kind rather than #448's, and the
    # pair therefore stops being evidence about *which* kind gets left. `Plot XY Profile`
    # (`IJ_Props.txt:178`, `ij.plugin.StackPlotter`) is plain `NotBuilt` with
    # [#389](https://github.com/aseeber/PyFiji/issues/389) open on it — buildable, like #414's
    # survivor and unlike #448's. So of the three landings that have reduced a two-class key
    # to one, two left a ticket somebody can take and one left a row nobody can, and the count
    # is the only thing the three have in common.
    # **6 -> 5 with [#357](https://github.com/aseeber/PyFiji/issues/357)**, a **fourth**
    # consecutive landing of the narrower shape.
    # `('submenu', 'Image > Color', 'specimen-dependent')` held exactly two classes under the
    # `spans`-only rule -- `ij.plugin.CompositeConverter` and `ij.plugin.LUT_Editor` -- and
    # building the first leaves the key owing a single reference. `len(span_only)` is unmoved
    # again at 46: the key survives, only its plurality is gone.
    #
    # The survivor is #414's kind a second time — `LUT...` (`IJ_Props.txt` `color11`,
    # `ij.plugin.LUT_Editor`) is plain `NotBuilt` with
    # [#371](https://github.com/aseeber/PyFiji/issues/371) open on it. So of the four
    # landings that have reduced a two-class key to one, three left a ticket somebody can
    # take and one left a row nobody can; the third entry called the count *"the only thing
    # the three have in common"* and the fourth does not change that.
    # **5 -> 4 with [#548](https://github.com/aseeber/PyFiji/issues/548)**, a **fifth** of the
    # narrower shape and the first whose key is in `Analyze`: under the `spans`-only rule
    # `('submenu', 'Analyze > Tools', 'specimen-dependent')` held exactly **two** classes,
    # `ij.plugin.Grid` and `ij.plugin.CalibrationBar`, and building `Grid...` leaves
    # `CalibrationBar` alone in it. `len(span_only)` is unmoved at 34 — the key survives and
    # only its plurality is gone — which is every entry above's signature and is what makes
    # this clause and the gap assertion two readings of one event rather than two facts.
    #
    # The survivor is the kind nobody can take yet: `Analyze > Tools > Calibration Bar...` is
    # `NeedsMechanism` on `Java2D's antialiased coverage` (#526), so of the five landings that
    # have reduced a two-class key to one, three left a ticket somebody can take and **two**
    # left a row nobody can — the entry above's *"the count is the only thing they have in
    # common"* holding at five.
    # **4 -> 3 with [#563](https://github.com/aseeber/PyFiji/issues/563)** and
    # **3 -> 2 with [#569](https://github.com/aseeber/PyFiji/issues/569)**, both in
    # `Analyze`, and the second is the first of the *narrower* shape whose survivor is a
    # row that was **left strictly smaller rather than untouched**. Under the `spans`-only
    # rule `('submenu', 'Analyze', 'specimen-dependent')` held `ij.plugin.Profiler`,
    # `ij.plugin.SurfacePlotter`, `ij.plugin.Histogram` and `ij.plugin.Distribution`;
    # `Surface Plot...` left it at #563 and `Histogram` at #569, and what is still owed
    # there are `Plot Profile` and `Distribution...`.
    #
    # `Distribution...` is the survivor worth naming, because it is **not** a row nobody
    # can take and it is not a row that was untouched: #569 built the class its refusal
    # named and rewrote the sentence to name the 250 lines of `HistogramWindow`'s own copy
    # of the drawing that are left. So the three kinds of survivor this ledger has counted
    # — a ticket somebody can take, a row nobody can, and now a row whose ticket got
    # cheaper without moving — are three, and the count alone still cannot tell them apart.
    #
    # **2 -> 1 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, and the key that
    # loses its plurality is `('submenu', 'Image > Stacks', 'specimen-dependent')`:
    # `ij.plugin.ZAxisProfiler` leaves it and `ij.plugin.Stack_Statistics` remains, behind
    # `IJ.setAutoThreshold`. So this is **#448's shape** — the single remaining owner is a
    # `NeedsMechanism` row that cannot be discharged by building it — and it is the third
    # such pair against three whose survivor was takeable.
    #
    # **One multi-class key is left and it is the one with no blocked class in it at all**:
    # `('submenu', 'File > Save As', 'specimen-dependent')`, holding
    # `ij.plugin.filter.AVI_Writer` and `ij.plugin.filter.Writer`. Derived, not recalled —
    # the `owed` comprehension three lines up is restricted to the specimen-dependent tier,
    # so the six multi-class keys a reader would find across the whole backlog are not this
    # count's population and only two of them ever were.
    assert sum(1 for v in owed.values() if len(v) > 1) == 1
    # **8 -> 7 with [#392](https://github.com/aseeber/PyFiji/issues/392)**, and this is the
    # same event the gap above records, seen from a third side. The widest key is still
    # `Image > Stacks @ specimen-dependent`; what left it is one *class*, not the key. Under
    # the `spans`-only rule that key would still owe a ticket and still owe references for
    # `ij.plugin.Slicer`, `ij.plugin.Projector`, `ij.plugin.MontageMaker` and the rest — which
    # is exactly why `span_only` held while `TICKETS` fell.
    # **7 -> 6 with [#374](https://github.com/aseeber/PyFiji/issues/374)**, and it is the entry
    # above verbatim one class later: the widest key is still `Image > Stacks @
    # specimen-dependent` and what left it is `ij.plugin.MontageMaker` alone. `span_only` held
    # at 46 for the same reason it held for #392 — the key owes references for `Slicer`,
    # `Projector`, `Orthogonal_Views`, `ZAxisProfiler`, `filter.StackLabeler` and
    # `SimpleCommands` still. Two landings, one key, the same 1 off this number and 0 off that
    # one, which is the clearest statement this pin can make that it counts classes and the
    # gap counts tickets.
    # **6 -> 5 with [#386](https://github.com/aseeber/PyFiji/issues/386)**, the same event a
    # third landing running and on the same key: `Image > Stacks @ specimen-dependent` loses
    # `ij.plugin.Slicer` and owes references for `Projector`, `Orthogonal_Views`,
    # `ZAxisProfiler`, `filter.StackLabeler` and `SimpleCommands`. `span_only` held at 46 for
    # the third time in a row, and the entry above's reading is now a measurement rather than a
    # pair: three consecutive landings, one key, 1 off this number and 0 off that one each time.
    # **5 -> 4 with [#482](https://github.com/aseeber/PyFiji/issues/482), and it is the first
    # time the key holding the maximum has *changed*.** The three entries above are one key
    # drawn down three landings running; this one drew a **different** key down by three and
    # the maximum moved to whatever was underneath.
    #
    # `File ▸ Save As @ specimen-dependent` held five classes — `Writer`, `AVI_Writer`,
    # `XYWriter`, `RoiWriter` and `MeasurementsWriter` — and one mechanism ticket discharged
    # the last three at once, leaving two. The maximum is now `Image ▸ Stacks @
    # specimen-dependent` **and** `Analyze ▸ Tools @ specimen-dependent`, tied at four, and
    # the message below no longer names a single key because there is not one.
    #
    # `span_only` held at 46 for the fourth time in a row, which is what says the fall was
    # class-keyed tickets leaving rather than a submenu group emptying.
    # **4 -> 3 with [#501](https://github.com/aseeber/PyFiji/issues/501)**, and the tie holds:
    # `Image ▸ Stacks @ specimen-dependent` loses `ij.plugin.StackEditor` and comes down to
    # `Orthogonal_Views`, `ZAxisProfiler` and `filter.StackLabeler`, which is exactly the size
    # `Analyze ▸ Tools @ specimen-dependent` already was. Two keys tied at four, one of them
    # falls by one, and they are tied again — so the message below still names both.
    #
    # It is the fourth consecutive landing to draw `Image ▸ Stacks` down (#392, #374, #386,
    # then this) and the first of the four to do it by *building a row* rather than by
    # finishing a class outright: `StackEditor` kept two rows in `MENU_ROWS` throughout and
    # what left this count is its third. A key owes a reference **per class with a
    # specimen-dependent row**, so a class can lose its last such row and stay in the tree —
    # which is the distinction between this pin and the `TICKETS` one above, stated for the
    # first time from the side where the class survives.
    # **3 -> 2 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, and the tie
    # **widens** rather than holding: `Image > Stacks @ specimen-dependent` loses
    # `ij.plugin.filter.StackLabeler` and comes down to `Orthogonal_Views` and
    # `ZAxisProfiler`, and what it lands on is a **three-way** tie at two --
    # `File > Save As` (`filter.Writer`, `filter.AVI_Writer`), `Image > Stacks` itself,
    # and `Analyze` (`Histogram`, `Profiler`). Derived, and the three are named because
    # a maximum of two is the floor above *every key owes one reference*: one more
    # landing on any of the three and this assertion is measuring a tie between seven
    # keys at one, which is a number that has stopped discriminating.
    #
    # Worth saying now rather than then: **this pin has a horizon and it is close.**
    # It exists to show that the `measures` clause raises tickets the `spans` clause
    # would not, and it does that by finding a submenu key that several classes crowd.
    # At two the crowding is a pair, and at one there is none — so the next ticket to
    # draw one of these three down should either re-point this assertion at
    # `sum(1 for v in owed.values() if len(v) > 1)` three lines up, which still has
    # three to lose, or say in its own write-up that the pin has bottomed out.
    assert max(len(v) for v in owed.values()) == 2, (
        "three keys tie at two references: File > Save As, Image > Stacks and Analyze, "
        "all specimen-dependent — File > Save As held five until #482 discharged three")
    # Drop `spans`: `NewPlugin` and `Compiler` lose the only clause that gave them a ticket,
    # because neither has a specimen-dependent row — 9 and 2 invariant rows across two
    # submenus each. Named, so a rule change that quietly re-covered them is still visible.
    #
    # **`LutLoader` was the first of the two named here until
    # [#372](https://github.com/aseeber/PyFiji/issues/372) discharged it**, which is the one
    # way a named example expires: it was 14 invariant rows across two submenus, the largest
    # this clause has ever carried, and it is now nobody's ticket. `Compiler` replaces it
    # rather than the list shrinking to one, because a single example cannot show that the
    # clause covers a *class* of tickets.
    #
    # **THIS WAS `count(set(), measuring) < TICKETS` UNTIL
    # [#370](https://github.com/aseeber/PyFiji/issues/370), AND THAT INEQUALITY WENT FALSE
    # WITHOUT THE CLAUSE CHANGING.** Discharging `ij.plugin.HyperStackMaker` took one class
    # key off the full rule and **none** off the span-dropped one — its two rows keyed to
    # `File ▸ New @ invariant` and `Image ▸ Hyperstacks @ invariant` there, and both groups
    # survive on other classes — so the two counts met at 84 while the two *queues* still
    # differ by seven keys in each direction. The count was always the weaker half: this
    # comment's own paragraph above says so about the other clause (*"the count alone would
    # survive a clause that moved rows between tickets without changing how many there are"*)
    # and the gap paragraph says a difference of two numbers should be computed from them.
    # So the claim is now the set difference, which cannot be satisfied by a coincidence of
    # sizes, and the two named classes below are members of it rather than a separate remark.
    span_dropped = {command_survey.ticket_key(r, set(), measuring) for r in backlog}
    only_spans = {command_survey.ticket_key(r, spanning, measuring)
                  for r in backlog} - span_dropped
    assert only_spans, "`spans` raises tickets the `measures` clause does not"
    # **`ij.plugin.Compiler` is no longer one of the two as of
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the reason is the clause
    # working rather than a gap in it: `spans` raises a ticket for a class with rows at more
    # than one *submenu*, and that class had two rows at two submenus until `Edit...` started
    # running. One row is at one submenu, so `spans` is idle and the class leaves `spanning`
    # exactly as the clause says it should. `ij.plugin.NewPlugin` is the control and is
    # unchanged: three rows over two submenus (`File ▸ New` and `Plugins ▸ New `), so `spans`
    # still raises it.
    #
    # The named pair is down to one and the claim above it is unchanged — `only_spans` is
    # still non-empty and `NewPlugin` is still a member of it. Named as a pair originally
    # because two members are harder to satisfy by coincidence than one; if this list ever
    # reaches zero the assertion above it is what fails, which is why that one is the set
    # difference rather than a count.
    for klass in ("ij.plugin.NewPlugin",):
        assert klass in spanning and klass not in measuring
        assert (command_survey.TICKET_CLASS, klass) in only_spans, (
            "named because the clause is the only reason this class has a ticket")
        assert not any(r["tier"] == command_survey.SPECIMEN_DEPENDENT
                       for r in backlog if r["klass"] == klass)


def test_the_unit_beats_the_three_it_was_chosen_over(app):
    """The comparison #142 turned on, kept as a test so the decision stays checkable.

    Not a re-derivation of the answer — a guard on the *reason* for it. Each rival is scored on
    the two axes the decision used, tickets and residual shared-class pairs, so a future change
    to the backlog that made a rival better would show up here rather than in a memory of a
    resolved ticket.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    backlog = command_survey.backlog_rows(rows, executer.COMMANDS)
    spanning, measuring = command_survey.ticket_rule(backlog)

    def score(assign):
        """Tickets, and the **distinct** ticket pairs a shared class couples.

        Distinct and not the per-class sum: pairs generated by two classes each would be
        double-counted otherwise. That is the same number `--pane backlog` prints for the
        groups, and the two disagreeing would mean the tool and the test were scoring different
        things — which is the whole failure `group_key` and `ticket_name` exist to prevent, one
        level up.
        """
        keyed = collections.defaultdict(set)
        for row in backlog:
            keyed[row["klass"]].add(assign(row))
        pairs = set()
        for keys in keyed.values():
            ordered = sorted(map(str, keys))
            pairs |= {(a, b) for i, a in enumerate(ordered) for b in ordered[i + 1:]}
        return len({assign(r) for r in backlog}), len(pairs)

    # ADR 0014 as it stood, the ticket's own recommendation, and the chosen rule.
    #
    # **147 -> 123 with #147, and the middle row did not move**, which is the finding this test
    # was built to be able to see. Building `SimpleCommands` took 24 of the 147 pairs out — the
    # hub's own 91 fell to 66 — while the rival that isolated spanning classes by tier stayed at
    # 96 tickets and 22 residual pairs, because those 22 were never this class's. So the ranking
    # is unchanged and the margin narrowed, which is exactly the kind of movement a resolved
    # decision needs a test to notice rather than a memory.
    # **76 and 123 with #154, so the residual pairs did not move at all.** Both classes it
    # built held rows in a single group, so taking them out cost one group and no pair — where
    # #147 cost 24 pairs and no group. Two tickets, two opposite readings of the same table, and
    # the margin over the rival is unchanged for the second time running.
    # **73/122 and 90/21 with [#151](https://github.com/aseeber/PyFiji/issues/151), from three
    # rows nobody built — and the rival moved further than the chosen unit did.** Three groups
    # went because each held exactly one of the removed rows, so the first rival lost 3 tickets;
    # the second lost **4**, because two of the three rows belong to classes that *span*
    # (`ij.plugin.ImageJ_Updater` also backs `Refresh Menus`, `ij.plugin.Compiler` also backs
    # `Compiler...` and `Edit...`), so removing a row can both delete a key and stop a class
    # spanning, which re-keys its survivors onto a submenu key that already exists.
    #
    # **The axis the decision actually turned on has not moved at all: residual pairs.** The
    # chosen rule is still 0 and both rivals are still not — 122 and 21. That is the ranking, and
    # it is unchanged for the third time running, which is what this test exists to notice.
    #
    # **[#165](https://github.com/aseeber/PyFiji/issues/165) made the first rival worse, which
    # is the one direction nothing here had produced before.** 72/133 → 71/135: it loses the
    # ticket `<roipopup> @ (no reference row)` and *gains* two residual pairs, because a row
    # with no class cannot couple two groups and those three rows had no class. So the defect
    # was flattering the losing rival — `ij.plugin.OverlayCommands` now spans four groups
    # instead of three, and two of the three pairs that adds are new (the third,
    # `<roipopup> @ invariant` with `Edit > Selection @ invariant`, was already contributed by
    # `ij.plugin.Selection`, which is why the arithmetic is +2 and not +3). The chosen rule is
    # still 0 and the ranking is unchanged for the fourth time running.
    #
    # **[#295](https://github.com/aseeber/PyFiji/issues/295) moved both rivals by the same
    # amount, which is a shape none of the four movements above produced.** 71/135 -> 69/134
    # and 89/22 -> 87/21: two tickets and one residual pair off each. Both rivals key on the
    # tier, and `ij.plugin.Zoom` held four invariant rows and four specimen-dependent ones in
    # one submenu — so it was two keys to the submenu rule *and* two keys to the class rule,
    # and finishing it costs them equally. The chosen rule is still 0 residual pairs and the
    # ranking is unchanged for the fifth time running.
    #
    # **[#304](https://github.com/aseeber/PyFiji/issues/304) is the sharpest case for the chosen
    # rule the queue has produced, and the two rivals move by different amounts for different
    # reasons.** 69/134 -> 68/131 and 87/21 -> 85/20.
    #
    # `ij.plugin.Clipboard`'s six rows sat in **three** `(submenu, tier)` groups —
    # `Edit @ invariant`, `Edit @ specimen-dependent`, `File > New @ specimen-dependent` — so to
    # the first rival the class was one coupling over three groups, which is three residual
    # pairs, and finishing it drops all three while only one group empties. **Three pairs for
    # six rows is the worst ratio any one class has contributed**, and it is #142's abstract
    # argument arriving with a class scattered over two menus and two tiers at once.
    #
    # The second rival loses **two** tickets for one row's worth of work, and that is the shape
    # worth reading: `spanning` is derived from the *backlog*, so once five of the six rows are
    # built the survivor (`Edit ▸ Paste`) leaves `Clipboard` inside a single submenu and the
    # class stops spanning. Both of its keys — `(Clipboard, invariant)` and
    # `(Clipboard, specimen-dependent)` — therefore disappear at once, and `Paste` is re-keyed
    # onto `Edit @ invariant`, which already exists because `Paste Control...` is there. So a
    # rule whose key depends on a derived property can lose two lines to a commit that finished
    # neither of them, which is the #151 re-keying hazard on the rule that was **not** chosen.
    # The chosen rule is still 0 residual pairs and the ranking is unchanged for the sixth time
    # running.
    #
    # **[#288](https://github.com/aseeber/PyFiji/issues/288) moves the first rival and nothing
    # else: 68/131 -> 68/129, 85/20 unchanged, 0 residual pairs for the seventh time running.**
    # `ij.plugin.OverlayCommands` keeps eight rows in the backlog, so no ticket closes on any
    # rule and the ticket counts hold — but its rows sat in four `(submenu, tier)` groups and
    # the six that left emptied none of them, so what falls is the coupling and not the queue.
    # Six built rows and two fewer residual pairs is the *first* time this test has recorded a
    # ticket moving the rival's second axis while moving neither axis of the other two, which
    # is what a partly-finished spanning class looks like: the class still spans, the groups
    # still exist, and two of the pairs between them no longer have a row to couple.
    #
    # **[#328](https://github.com/aseeber/PyFiji/issues/328) moves both rivals and the chosen
    # rule stays at 0 for the eighth time running: 68/129 -> 67/123 and 85/20 -> 84/19.**
    # `ij.plugin.filter.RankFilters`' ten rows sat in **two** `(submenu, tier)` groups —
    # `Process > Filters @ specimen-dependent` and `Process > Noise @ invariant` — and nine of
    # them ran. **Six residual pairs off the first rival is the largest single fall that figure
    # has taken**, and one of the two groups empties outright.
    #
    # The second rival loses one ticket and one pair, and the mechanism is #304's exactly:
    # `spanning` is derived from the *backlog*, so once nine rows are built the survivor
    # (`Remove Outliers...`) leaves the class inside a single submenu, the class stops spanning,
    # and its `(RankFilters, invariant)` key is replaced by `Process > Noise @ invariant`. What
    # separates the two cases is what the replacement key costs: #304's `Edit @ invariant`
    # already existed, so a ticket vanished; here it did not, so one vanishes and one appears
    # and the *net* is still -1 because the class had two keys and now has none. Two commits,
    # one rule, and the arithmetic only agrees by accident — which is the argument for a rule
    # whose key does not depend on a derived property.
    #
    # **[#303](https://github.com/aseeber/PyFiji/issues/303) moves both rivals by one apiece and
    # the chosen rule stays at 0 for the ninth time running: 67/123 -> 66/122 and 84/19 ->
    # 83/19.** `ij.plugin.Animator`'s four rows sat in two `(submenu, tier)` groups and **all
    # four** ran, so this is the first entry in this comment with no survivor anywhere in it.
    #
    # What that buys is a clean reading of the second rival, which the two entries above could
    # only give with a re-keying mixed in. The class had exactly **one** key —
    # `(Animator, invariant)`, because every row is invariant — and finishing every row removes
    # it with nothing to replace it: one ticket off, and no ticket on. **The residual pairs do
    # not move at all**, which is the half worth noticing: a residual pair is a coupling between
    # a class and a `(submenu, tier)` group, and this class's only group of its own emptied
    # while the group it shared kept every row it had from other classes. So a rival that loses
    # a whole ticket can lose no coupling, and the two figures are measuring different things
    # even when they move together — which is what the first rival's -1/-1 here hides.
    #
    # **[#306](https://github.com/aseeber/PyFiji/issues/306) moves the first rival by one and
    # the second by two, and the chosen rule stays at 0 for the tenth time running: 66/122 ->
    # 65/121 and 83/19 -> 81/18.** `ij.plugin.Hotkeys`' seven rows sat in two `(submenu, tier)`
    # groups of **one** submenu — `Plugins > Shortcuts` at both tiers — and three ran, so the
    # specimen-dependent group empties and the invariant one keeps the four rows this ticket
    # declined plus a fifth that was never this class's.
    #
    # **The second rival falling by two is the reading here, and it is the sharpest instance of
    # #304's mechanism in this comment.** That rule keys a spanning class by `(klass, tier)`, so
    # this class held **two** tickets while it spanned. Its three built rows are the whole of
    # one group, so it stops spanning; its four survivors then key by submenu to
    # `Plugins > Shortcuts @ invariant` — a key that **already existed**, for `List Shortcuts`.
    # Two tickets off and none on, against the chosen rule's one. A rule that keys on a derived
    # property loses two lines where the class had one line's worth of work left, which is the
    # argument this whole test is for.
    #
    # **[#326](https://github.com/aseeber/PyFiji/issues/326) moves the first rival by one and
    # the second by one, and the chosen rule stays at 0 for the eleventh time running: 65/121
    # -> 64/120 and 81/18 -> 80/18.** `ij.plugin.WindowOrganizer`'s four rows were the whole
    # of `Window` at both tiers, so this is the **only** entry in this comment where all three
    # rules agree on the size of the move: one ticket off each, no residue, no re-keying and no
    # coupling. A class whose rows are one submenu's entire backlog is the case the three rules
    # cannot be told apart on — which is worth recording because every other entry above is an
    # argument built on a disagreement, and this one shows what their agreement looks like.
    # **[#372](https://github.com/aseeber/PyFiji/issues/372) moves all three rules by one, and
    # it is the second entry here where they agree** — 64/120 -> 63/119, and see the second
    # rival's own paragraph below for its half. #326's is the other agreement and the two
    # agree for opposite reasons: there a class's rows were one submenu's entire backlog at
    # both tiers, and here they are one submenu's entire backlog at **one** tier while the
    # class's other row is in a submenu group that survives on seven other classes'
    # (`File ▸ Import @ invariant`). So `Image ▸ Lookup Tables @ invariant` empties, one line
    # goes off every rule, and the fourteenth row costs none of them anything.
    #
    # The residual pair falling with it is the same event: an emptied group is one fewer
    # coupling between a class and a `(submenu, tier)` key, and the only class in that group
    # was this one.
    # **[#365](https://github.com/aseeber/PyFiji/issues/365) moves this rival by TWO where it
    # moves the chosen rule by one, and it is the only entry here that does** -- 63/119 ->
    # 61/118, against `TICKETS` 87 -> 86. `ij.plugin.Converter`'s seven rows are the whole of
    # `Image > Type` at **both** tiers, so this rule holds two lines for one class and both
    # empty at once; the chosen rule holds one, because a spanning-and-measuring class is
    # keyed by the class. That is #306's and #326's reading arriving on the *first* rival
    # rather than the second, and it is the cleanest argument in this comment for keying a
    # spanning class by the class: a plain `(submenu, tier)` queue reports two items of work
    # where there is one method to transcribe, and the two items cannot be taken separately
    # -- the five invariant rows and the two specimen-dependent ones are the same dispatch.
    #
    # The residual pair falls with it for #372's reason, and by one rather than two: both
    # emptied groups belonged to this one class, so the two lines were one coupling.
    # **[#377](https://github.com/aseeber/PyFiji/issues/377) moves this rival by NOTHING and the
    # residual pair by one, against `TICKETS` 86 -> 85** -- 61/118 -> 61/117.
    # `ij.plugin.Resizer` spans two groups and is the last class in neither: `Scale...` keeps
    # `Image @ specimen-dependent` and `Canvas Size...` keeps `Image ▸ Adjust @
    # specimen-dependent`. So the plain `(submenu, tier)` queue reports the **same 61 items of
    # work** after two rows were discharged, which is #353's entry below in its stronger form:
    # there the rival could not see a finished one-row ticket, and here it cannot see a
    # finished *two-row, two-submenu* one. Only the coupling count moves, because the class
    # left both groups without emptying either.
    # **[#370](https://github.com/aseeber/PyFiji/issues/370) does the same thing again** --
    # 61/117 -> 61/116, against `TICKETS` 85 -> 84. `ij.plugin.HyperStackMaker` spans
    # `File > New @ invariant` and `Image > Hyperstacks @ invariant` and is the last class in
    # neither: the first keeps `ij.plugin.NewPlugin`'s `Text Window` and the second keeps
    # `HyperStackConverter`'s two rows and `HyperStackReducer`'s one. So a plain
    # `(submenu, tier)` queue reports 61 items of work before and after, for the **second
    # consecutive** spanning class -- and the two are not the same case: #377's spans two
    # *tiers* of neighbouring submenus and measures, this one spans two submenus at one tier
    # and does not, so the rival is blind to both halves of #142's rule rather than to one.
    # **[#391](https://github.com/aseeber/PyFiji/issues/391) does it a third consecutive
    # time** -- 61/116 -> 61/115, against `TICKETS` 84 -> 83. `ij.plugin.StackReverser` spans
    # `Image > Stacks > Tools  @ specimen-dependent` and `Image > Transform @
    # specimen-dependent` and is the last class in neither, so the plain `(submenu, tier)`
    # queue reports 61 items of work before and after and only the coupling count falls.
    #
    # And this one is the **second** of the three whose two rows are one argument, after
    # #370's -- `ij.plugin.HyperStackMaker`'s two props entries are bare class names as well,
    # where #377's `Resizer` has `""` and `crop`. So a queue keyed by submenu reports these two
    # as two units of work in two places when they are **one behaviour the menu draws twice**:
    # one statement, and `command-effects.tsv:206` and `:219` recorded identical cells. Not
    # merely a coupling the rival cannot see but a *duplicate* it cannot see -- which was as
    # true of #370's pair and is written down here rather than there because this ticket is
    # where the identity was measured three ways instead of read off one table.
    #
    # **[#393](https://github.com/aseeber/PyFiji/issues/393) does it a fourth consecutive
    # time** -- 61/115 -> 61/114, against `TICKETS` 83 -> 82. `ij.plugin.SubstackMaker` spans
    # `Image > Stacks > Tools  @ invariant` and `Image > Hyperstacks @ invariant` and is the
    # last class in neither, so the plain `(submenu, tier)` queue reports 61 items of work
    # before and after and only the coupling count falls. Third of the four whose two rows are
    # **one argument**, and the first where the duplicate is witnessed by a digest taken in a
    # second JVM rather than by two cells read side by side.
    #
    # **[#412](https://github.com/aseeber/PyFiji/issues/412) breaks the run of four** --
    # 61/114 -> 59/113, against `TICKETS` 81 -> 80. This is the first entry in this block
    # where the rival's *item* count moves too, and the reason is that
    # `ij.plugin.filter.Binary` spans two **tiers of one submenu** rather than two submenus:
    # `Process > Binary @ specimen-dependent` (eight rows) and `Process > Binary @ invariant`
    # (one), so a `(submenu, tier)` queue was already holding both and both empty together.
    # So the four consecutive entries above measured the rival's blindness to a class that
    # spans *sideways*, and this one measures what happens when it spans *downwards*: the
    # rival gets the right answer, one commit late and for the wrong reason, because it
    # counted the same work as two units until the moment both were finished.
    #
    # **[#352](https://github.com/aseeber/PyFiji/issues/352) is the first entry here where the
    # rival's item count holds and the coupling count falls *because a class stopped
    # spanning*** -- 59/113 -> 59/112, against `TICKETS` 80 -> 79. Nothing was lifted out of a
    # submenu key and nothing emptied: `Process > FFT @ invariant` holds `FFT Options...`
    # before and after. What changed is that `ij.plugin.FFT` fell from five backlog rows to
    # one when the transform landed, so it no longer spans, its class ticket vanished and its
    # last row fell **back** into the submenu key it had been lifted out of. The rival cannot
    # see that at all -- it never lifted the row out, so its own count was right the whole
    # time and is right now for a third distinct reason.
    #
    # **[#337](https://github.com/aseeber/PyFiji/issues/337) moves this rival and the chosen
    # rule by one each** -- 59/112 -> 58/112, against `TICKETS` 79 -> 78 -- which is the case
    # where the two agree completely, and the first entry here to record one. `Image > Stacks
    # @ invariant` held one row backed by a class that backs no other, so there was nothing
    # for either rule to key differently: the submenu key empties, the chosen rule's submenu
    # ticket empties, and no pair is created or destroyed. Worth the line because every entry
    # above it is a disagreement, and a rival that never agreed anywhere would be a rival
    # nobody had to argue against.
    #
    # **[#433](https://github.com/aseeber/PyFiji/issues/433) is #412's shape again and the
    # cleanest instance of it** -- 58/112 -> 56/111, against `TICKETS` 78 -> 77.
    # `ij.plugin.filter.Shadows` spans two tiers of one submenu, so the rival was already
    # holding `Process > Shadows @ specimen-dependent` and `Process > Shadows @ invariant`
    # as two items and both empty together: the rival loses **two** lines where the chosen
    # rule loses one, and the coupling count loses the single pair those two were.
    #
    # It is cleaner than #412's because nothing else lives in the submenu.
    # `Process > Binary @ invariant` survived #412 -- `ij.plugin.filter.EDM` and `Options...`
    # were still in it, which is the whole subject of the #351 note below -- so #412's two
    # lines went only once those had gone too. Here `IJ_Props.txt:256-265` is nine rows and a
    # separator, all one class, so the two lines and the one pair leave on the same commit
    # the rows do. The rival is right, one rule late, and for the reason it is always right
    # about a downward span: it counted two units of work that were never separable.
    #
    # **[#427](https://github.com/aseeber/PyFiji/issues/427) is the *other* span and the
    # rival's worst case** -- 56/111 -> 56/108, against `TICKETS` 77 -> 76. The rival's line
    # count does **not move at all**: `ij.plugin.filter.Filters`' six rows sit in
    # `Edit @ specimen-dependent`, `Process @ specimen-dependent` and
    # `Process > Noise @ specimen-dependent`, and every one of those three still holds rows
    # of other classes, so no key of the rival's empties. What it loses is **three** coupled
    # pairs at once, because those three submenu keys were pairwise coupled through this one
    # class and now are not.
    #
    # So across the two most recent entries the rival fails in both directions: on a
    # *downward* span (#433) it counts two units of work that were never separable, and on a
    # *sideways* one it counts three keys that could never have been worked independently
    # and does not notice when they stop being coupled. The chosen rule loses exactly one
    # line for each, which is the one number that matches the work.
    # **(56, 108) -> (55, 107) with [#426](https://github.com/aseeber/PyFiji/issues/426)**,
    # both halves by one, and the rival agrees with the chosen rule for once in a way that
    # is worth naming: `ij.plugin.filter.Filler`'s four `Edit` rows are the whole of
    # `Edit @ specimen-dependent`, so keying on the submenu retires that key exactly when
    # keying on the class retires the class ticket. The fifth row, `Analyze ▸ Label`, is not
    # alone in `Analyze @ specimen-dependent`, so it moves the residual and not the key
    # count. A spanning class whose rows fill one side's group and not the other's is the
    # one shape in which this rival tracks the chosen rule by accident, and it is the shape
    # #142's spanning clause exists to stop being an accident.
    #
    # **(55, 107) -> (54, 107) with [#432](https://github.com/aseeber/PyFiji/issues/432)**,
    # the key count alone, and it is the rival's **best** case — the mirror of #427's worst,
    # over the same submenu key. `ij.plugin.filter.SaltAndPepper` backs one row, so it
    # couples nothing to anything and the rival's coupling count cannot move; and the row is
    # the last one in `Process > Noise @ specimen-dependent`, so the key empties and the
    # rival loses exactly the one line the chosen rule loses. A one-row class is the only
    # shape in which every rule agrees, because there is nothing to disagree about: no span,
    # no coupling, one unit of work however it is keyed.
    #
    # Which is worth recording beside #427's entry three paragraphs up rather than instead of
    # it. That one named these three submenu keys as *still holding rows of other classes*;
    # this row was the holder, and the two entries between them are the whole life of
    # `Process > Noise @ specimen-dependent` under the rival rule.
    #
    # **(54, 107) -> (53, 107) with [#379](https://github.com/aseeber/PyFiji/issues/379)**,
    # the key count alone and the rival's best case a *second* time, two landings running.
    # `ij.plugin.Scaler` backs one row and it is the last in `Image @ specimen-dependent`,
    # so the key empties and the rival loses the one line the chosen rule loses. The
    # paragraph above called that *"the only shape in which every rule agrees"*; this is the
    # repeat, and the repeat is what makes it a shape rather than a coincidence — a one-row
    # class has no span to key on and no coupling to lose, so the rules cannot disagree
    # about it and the queue's whole design question is silent on the commonest ticket there
    # is.
    #
    # **(53, 107) -> (52, 107) with [#411](https://github.com/aseeber/PyFiji/issues/411)**,
    # the key count alone and the rival's best case a **third** time, three landings running
    # -- and the third is the one that makes the shape's boundary readable rather than only
    # its centre. #432's key was `Process > Noise @ specimen-dependent` and #379's was
    # `Image @ specimen-dependent`; this one is `Process @ specimen-dependent`, a *top-level*
    # menu key, and the rival empties it for the same reason both others emptied: one class,
    # one row, nothing left behind. What separates this instance from #392's, where the pin
    # did not move at all, is not the class and not the rule -- it is whether the submenu had
    # a second unbuilt row in it, which no rule under test can see.
    #
    # **(52, 107) -> (51, 107) with [#371](https://github.com/aseeber/PyFiji/issues/371)**, the
    # key count alone and the rival's best case a **fourth** time, four landings running. The
    # key is `Image > Color @ specimen-dependent` and `ij.plugin.LUT_Editor` is the one class
    # in it — so this is the same shape as the three above and adds one thing to the boundary
    # the third made readable: the submenu was emptied to one row by a *different* ticket
    # (#357's `Make Composite`, a landing earlier), not by this class shrinking. So *"whether
    # the submenu had a second unbuilt row in it"* is not a property of the ticket at all, it
    # is a property of the ticket **before** it, which is why no rule under test can see it
    # and why four consecutive best cases say nothing about the next one.
    # **(51, 107) -> (50, 106) with
    # [#502](https://github.com/aseeber/PyFiji/issues/502)**, and it is the first entry here
    # where **both** numbers move. The key is `Process > FFT @ invariant`, emptied by
    # `FFT Options...` running -- so the key count falls the way it has in the four entries
    # above -- and the residual-pair count falls with it, which those four did not do,
    # because that group's one row was also the only row of its class left in the backlog.
    # The four best cases above each kept a residual pair behind; this one does not, and
    # what decides it is again a property of the rows *beside* the one that landed rather
    # than of the rule.
    # **(50, 106) -> (48, 83) with [#500](https://github.com/aseeber/PyFiji/issues/500)**, and it is by
    # far the largest movement this line has recorded — two keys and **twenty-three**
    # residual pairs. The keys are `File > Show Folder`'s two tiers, emptied by the
    # three rows that run. The residual count falls by twenty-three because
    # `ij.plugin.SimpleCommands` is the backlog's hub: every pair it had with every
    # other class in those two groups goes with the rows, and a hub leaving a group
    # costs the score the whole fan rather than one pair.
    #
    # The entry above is what this contradicts in scale and confirms in kind: it said
    # the two numbers move together only when a group's last row is also its class's
    # last row in the backlog. Here the class keeps eleven other groups and the pairs
    # still go, because they were pairs *inside* the two that emptied. So the rule is
    # about the **group** and not about the class, which four consecutive single-row
    # landings could not have shown.
    # **(51, 107) -> (51, 104) with [#501](https://github.com/aseeber/PyFiji/issues/501)**, and
    # it is the **inverse** of the four best cases above: the key count does not move at all
    # and the coupling count falls by three. Not one of the three rows was the last in its
    # submenu key — `File @ invariant` keeps `Save`, `Revert` and `Quit`, and
    # `Image ▸ Stacks @ specimen-dependent` keeps three classes — so the rival rule loses no
    # line, while every row that leaves the backlog unlinks it from whatever else shares its
    # submenu.
    #
    # Four landings in which the rival moved exactly as the chosen rule did, then one in which
    # it did not move at all. What separates them is the property #411's entry named and
    # #371's called a property of the *previous* ticket: whether the submenu had another
    # unbuilt row in it. Here all three did, and the reading that follows is the one those five
    # entries were circling — **the two numbers answer different questions and only the second
    # is about the rows this ticket built.**
    # **(48, 79) -> (48, 76) with [#508](https://github.com/aseeber/PyFiji/issues/508)**, and
    # it is #501's shape with the fall three times as deep: the key count does not move and
    # three residual pairs go. No `(submenu, tier)` group emptied — `Analyze @ invariant`
    # keeps `Set Measurements...` and `<roipopup> @ invariant` keeps `Roi Defaults...` — so
    # the rival rule loses no line; what it loses is `ij.plugin.filter.Analyzer`'s pairings
    # inside the groups the two `Measure` rows were its only presence in.
    #
    # Worth one line because it is the clearest case yet of *why* this rival is kept: a
    # ticket whose own unit fell by one (a class ticket dissolving, not emptying) moved this
    # number by three, in groups where nothing was built at all. The pair count is a measure
    # of how tangled the backlog is and never of how much of it is left.
    # **(48, 76) -> (45, 65) with [#509](https://github.com/aseeber/PyFiji/issues/509)**, and
    # it is the first entry here where **both** numbers move and the key count moves by three.
    # Three `(submenu, tier)` groups empty outright -- `Help > About Plugins @ invariant`,
    # `Image > Stacks > Tools  @ invariant` and `Analyze > Gels @ invariant` -- which is what
    # six rows landing across exactly three groups does. The eleven residual pairs that go
    # with them are `GelAnalyzer`'s four rows' pairings inside the group they shared, which is
    # why the pair count falls three times as fast as the key count: a group of four rows
    # carries six pairs of its own before any cross-group pairing is counted.
    # **(45, 65) -> (44, 41) with [#516](https://github.com/aseeber/PyFiji/issues/516)**,
    # and the residual-pair fall of **twenty-four** is the largest this figure has recorded --
    # larger than #500's twenty-three, which the entry for it called *"by far the largest
    # movement this line has recorded"*. The cause is the same and is worth restating because
    # the two tickets are nothing alike otherwise: `ij.plugin.SimpleCommands` is the backlog's
    # hub, four of its twelve rows land, and a hub leaving a group costs the score the whole
    # fan rather than one pair. Three of the hub's ten groups go (`File > Import @ invariant`
    # and both tiers of `Image > Transform`) while only one of them empties from the backlog,
    # so the key count falls by one and the coupling count by twenty-four.
    #
    # Read against #508's entry two paragraphs up -- a ticket whose own unit fell by one moved
    # this number by three -- the pair is the sharpest statement in this comment of what the
    # rival measures: #508 moved three pairs with no group emptying, and this one moves
    # twenty-four with one. Neither number is about how much backlog is left.
    # **(44, 41) -> (43, 38) with [#517](https://github.com/aseeber/PyFiji/issues/517)**, on
    # **one** row -- `File > Save` -- and it is the inverse of the entry above. There a hub's
    # four rows cost one key and twenty-four pairs; here a single row costs one key and three,
    # because `File @ specimen-dependent` held **exactly that one backlog row** and empties
    # with it. Measured rather than inferred: the bare `File` submenu keeps only its
    # `invariant` and `(not measured)` groups afterwards.
    #
    # So this ledger now has both ends of the rival's range measured on adjacent tickets: one
    # row can cost three pairs and four rows can cost twenty-four, and the ratio runs the
    # opposite way to the row count. **The pair count is a property of where the row sat, not
    # of how many rows left** -- the thing this comment has been saying from four directions,
    # now said from the smallest movement available.
    # **(43, 38) -> (43, 36) with [#519](https://github.com/aseeber/PyFiji/issues/519)**, on
    # **three** rows -- and the key count does not move at all, which is a shape neither end
    # of the measured range above has. Two of the three (`Add Image...`, `List Elements`) sat
    # in `Image > Overlay @ invariant`, which still holds five backlog rows, so they cost
    # nothing; the third (`Image to Selection...`) was `ij.plugin.OverlayCommands`' **only**
    # row in `Edit > Selection @ invariant`, a group with sixteen other rows that does not
    # empty. So the class's key set falls 3 -> 2 and the two pairs it loses are both pairings
    # *with a group that is still there*.
    #
    # That is the rival's own claim stated as plainly as it can be: **the pair count can fall
    # while nothing empties and while the backlog's own groups are untouched**, because what
    # it measures is a class's spread across groups. #508 moved it by three with no group
    # emptying and this moves it by two the same way, on three times the rows -- so even the
    # *direction* of the ratio to rows is not stable, which the entry above had only shown
    # for its magnitude.
    # **(43, 36) -> (42, 35) with [#518](https://github.com/aseeber/PyFiji/issues/518)**, on
    # **two** rows, and both numbers move by one — which is the shape this ledger has the
    # fewest entries for. `NaN Background` was `ij.plugin.filter.ImageMath`'s only row in
    # `Process > Math @ invariant`, so that group empties (key count -1) and the class's one
    # pairing with it goes (pair count -1); `Measure Overlay` sat in
    # `Image > Overlay @ invariant`, which still holds four backlog rows, so it costs
    # neither.
    #
    # So two rows moved the pair count by one, where #508's three rows moved it by three and
    # #517's one row moved it by three. **The ratio to rows has now been measured at 3:1,
    # 1:1 and 1:2** across four adjacent tickets, which is as close to a demonstration that
    # it is not a ratio at all as this ledger can get without a counter-example in the other
    # direction.
    # **(42, 35) -> (41, 35) with [#527](https://github.com/aseeber/PyFiji/issues/527)**, on
    # **one** row, and this is the counter-example that entry said it lacked: the key count
    # falls and the **pair count does not move at all**. `Edit > Paste` was
    # `ij.plugin.Clipboard`'s only backlog row anywhere, so the class leaves the backlog
    # entirely and `Edit @ invariant` empties with it — but a class with **one** key
    # generates no pair at all (`score`'s inner loop is over ordered key *pairs*), so there
    # was nothing here for it to take away.
    #
    # **A class with a single backlog row is visible to the key count and invisible to the
    # pair count**, and that is the direction the ledger above says it has never measured:
    # #508 moved the pairs by three with no key emptying, #517 by three on one row, #519 by
    # two with the keys flat, #518 by one each. The set of measured ratios is now 3:1, 1:1,
    # 1:2 and 1:0, with a specimen of the pair count holding while a group empties — which
    # is the mirror of #519's finding and closes it from the other end.
    # **(41, 35) -> (40, 35) with [#528](https://github.com/aseeber/PyFiji/issues/528)**, on
    # **two** rows, and it is the entry directly above repeated — key count down, pair count
    # flat — by two classes at once rather than by one. `ij.plugin.TextWriter` and
    # `ij.plugin.TextFileReader` each had exactly **one** backlog row in the whole tree, so
    # neither generated a pair and neither can take one away; the key that empties is
    # `File > Save As @ invariant`, which held the first of them and nothing else.
    #
    # So the 1:0 ratio #527 contributed is now measured twice, and the second time with two
    # rows instead of one. That matters because #527's reading could have been a property of
    # *single-row landings*: here two rows leave, the key count moves by one and the pair
    # count by none, so what the pair count is blind to is a **class with one key**, not a
    # commit with one row.
    # **(40, 35) -> (39, 34) with [#526](https://github.com/aseeber/PyFiji/issues/526)**:
    # one row leaves and **both** counts fall by one, which settles the open question two
    # entries above. #527's 1:0 and #528's 2:0 both came from classes holding a single key;
    # here `ij.plugin.OverlayCommands` held exactly **two** keys under this rule — its three
    # surviving rows in one `(submenu, tier)` and `Flatten` alone in another — so losing one
    # of them removes the class's only pair. The pair count is blind to a class with one key
    # and sees a class with two the moment it drops to one, which is the smallest movement
    # this score can make and the one the ledger had not measured.
    # **(39, 34) -> (39, 33) with [#539](https://github.com/aseeber/PyFiji/issues/539)**:
    # two rows leave, the group count holds and the pair count falls by one — the
    # *complement* of the entry above. There `ij.plugin.OverlayCommands` dropped from two
    # keys to one; here `ij.gui.RoiDefaultsDialog` drops from two keys to **none**, because
    # both of its rows are the same label and both went at once. So the pair count moves by
    # one whether a two-key class loses one key or loses both, and this landing is the
    # measurement that says the score cannot tell those apart. The group count holds for the
    # reason `BACKLOG_GROUPS` does: `Edit > Options @ invariant` keeps fourteen rows and
    # `<roipopup> @ invariant` keeps three.
    # **(37, 33) -> (36, 33) with [#556](https://github.com/aseeber/PyFiji/issues/556)**:
    # two rows leave, the group count falls by one and the pair count **holds** — which is
    # the #539 entry above inverted and the first time this score has moved in that
    # direction. `Process > Noise @ invariant` empties, taking the group; the pair count is
    # blind to it because `ij.plugin.filter.RankFilters` had exactly **one** key under this
    # rule, and a class with one key is what the entry two paragraphs up says this score
    # cannot see. The landing's other row leaves `Process > Math @ specimen-dependent`
    # standing on `Macro...`, so it moves neither number.
    # **(36, 33) -> (35, 32) with [#554](https://github.com/aseeber/PyFiji/issues/554)**:
    # three rows leave and **both** counts fall by one, from a class that under this rival
    # rule held exactly **two** keys. `ij.plugin.frame.ContrastAdjuster` is
    # `Image > Adjust @ invariant` (two rows) and `Image > Adjust @ specimen-dependent`
    # (one), so it is the #539 shape — a two-key class losing both — except that here the
    # second key does **not** empty, because `Threshold...` is still in it.
    #
    # So this is the first landing where a class drops from two keys to **one** and the
    # group count falls anyway, which the #539 and #526 entries between them had ruled out:
    # #526's both-fall case was a class dropping to zero keys with the group emptying, and
    # #539's pair-only case was a class dropping to zero keys with the group surviving.
    # What makes it possible is that the two keys are the **same submenu at two tiers** —
    # the one key the class vacates is also the one group nothing else is in. The score
    # cannot express that: it sees one key gone and one pair gone and would read this
    # identically if the two keys had been in unrelated submenus.
    # **(35, 32) -> (34, 32) with [#555](https://github.com/aseeber/PyFiji/issues/555)**: one
    # label on two paths leaves, the group count falls by one and the pair count **holds** —
    # #556's shape, by the same mechanism in a different submenu. `Image > Adjust @
    # specimen-dependent` is the group `Threshold...` was the last row of, and it is the key
    # the #554 entry one paragraph up says *did not empty then*; it empties now. The pair
    # count is blind because `ij.plugin.frame.ThresholdAdjuster` held exactly one key under
    # this rule and a one-key class is what this score cannot see.
    #
    # Read with the entry above, the two landings are one finding: `Image > Adjust` lost a
    # group on the first and a *different* group on the second, a tier apart, and the rival
    # rule registered the first and not the second.
    # **(34, 32) -> (33, 32) with [#562](https://github.com/aseeber/PyFiji/issues/562)**:
    # two rows leave, the group count falls by one and the pair count **holds** — #555's and
    # #556's shape a third time, and for a reason neither of them had. There the pair count
    # was blind because the class held exactly one key under this rule; here
    # `ij.plugin.filter.Convolver` holds one key too, but the landing's *other* row
    # (`Calibrate...`) is in a key that does not empty at all, so the pair count has two
    # separate reasons not to move and the score cannot distinguish them.
    #
    # Which is the clearest statement yet of what this rival is blind to: `(submenu, tier)`
    # pairs cannot see a **class** becoming a ticket, and the chosen rule's `measures`
    # clause is exactly a class-level reading of the tier column. `span_only` above is where
    # the same landing does separate the two.
    # **(33, 32) -> (32, 32) with [#570](https://github.com/aseeber/PyFiji/issues/570)**:
    # one row leaves, the group count falls by one and the pair count **holds** -- the same
    # shape a fourth time, and for the fourth distinct reason. #555's and #556's blindness
    # was a one-key class; #562's was a second row in a key that does not empty; here the
    # emptied key is `Analyze @ specimen-dependent` and `ij.plugin.Profiler` held it under
    # the *class* clause, so the rival never had a pair to lose. Four landings, one score
    # unmoved, four different ways of not seeing a class become a ticket.
    # **(32, 32) -> (31, 32) with [#578](https://github.com/aseeber/PyFiji/issues/578)**:
    # one row leaves, the group count **holds** and the pair count **falls** — which is the
    # first time in this ledger that the two have moved in that direction, and it is the
    # four entries above read backwards.
    #
    # Those four were *the chosen rule sees a class become a ticket and the rival does
    # not*. Here the rival loses a line and the chosen rule's group count does not, because
    # `Process @ specimen-dependent` keeps rows while `ij.plugin.filter.ImageMath`'s own
    # `(submenu, tier)` pair runs out — `Macro...` was the last `Process ▸ Math` row at that
    # tier. So the rival is not uniformly blind: it is blind to a class *becoming* a ticket
    # and sighted about a class *finishing*, and five landings were needed to separate the
    # two because only a class with rows at more than one tier can tell them apart.
    # **(31, 32) -> (30, 32) with [#580](https://github.com/aseeber/PyFiji/issues/580)**:
    # one row leaves, the group count falls by one and the pair count holds — and this time
    # the rival and the chosen rule agree on *everything*. `ij.plugin.HyperStackConverter`
    # is invariant, so it was never a class key under the chosen rule either (see `TICKETS`);
    # its one backlog row sat in `Image > Hyperstacks @ invariant` under both schemes, and
    # that key empties under both. The pair count holds because the class contributed no
    # pair to begin with: both its rows are in one group, so there was never a second key to
    # couple it to.
    #
    # That is the entry this ledger has not had, and it is the control for the five above.
    # Those five each recorded the rival being blind to something — a class becoming a
    # ticket four different ways, then a class finishing. Here there is nothing to be blind
    # to: a one-row, one-group, invariant class is the case where the two rules are the same
    # rule, and the score moving in lockstep is what that looks like. Five landings of
    # divergence and one of agreement is a better argument for the chosen rule than six of
    # divergence would be, because it says the gap is produced by the clause rather than by
    # the arithmetic.
    # **(30, 32) -> (29, 32) with [#579](https://github.com/aseeber/PyFiji/issues/579)**:
    # one row leaves, the group count falls by one and the pair count holds — the second
    # consecutive landing where the rival and the chosen rule agree on everything, and for
    # the **opposite** reason to the entry above.
    #
    # There `ij.plugin.HyperStackConverter` was invariant, so the chosen rule's `measuring`
    # clause never fired and the class was never a class key. Here `ij.plugin.StackPlotter`
    # **is** `measuring` — `command-effects.tsv:203` is a whole-image digest — so it *was* a
    # class key under the chosen rule, and the two schemes still move together because the
    # class backs exactly one row and that row was the last one under its `(submenu, tier)`
    # pair. A one-row class is where every keying scheme collapses onto the same partition.
    #
    # So the two consecutive agreements are not one phenomenon: one is a class the chosen
    # rule never promoted, the other is a class it promoted and that had nothing to promote.
    # The gap between the schemes needs a class with **more than one row**, which is what the
    # six divergences above all are.
    # **(29, 32) -> (28, 32) with [#588](https://github.com/aseeber/PyFiji/issues/588)**, a
    # third consecutive landing where the rival and the chosen rule agree — and for a third
    # distinct reason. #580's class was invariant so `measuring` never fired; #579's was
    # `measuring` and so *was* a class key, and the row was the last under its pair anyway;
    # `ij.plugin.frame.Fitter` is **neither** clause's, so the chosen rule filed it by
    # submenu and tier exactly as this rival does. Three one-row classes, three different
    # routes to the same agreement, and the entry above's reading holds through all of them:
    # the gap between the schemes needs a class with more than one row.
    #
    # **(28, 32) -> (27, 32) with [#589](https://github.com/aseeber/PyFiji/issues/589)**: a
    # **third** consecutive landing where the rival and the chosen rule agree, and a third
    # distinct reason. #580's class was invariant so the `measuring` clause never fired;
    # #579's was `measuring` but backed one row; `ij.plugin.AboutBox` is invariant *and*
    # backs one row, so it is both of the previous two cases at once and neither scheme had
    # anything to disagree about.
    #
    # Three agreements in a row is the longest this comparison has had, and it is not
    # evidence against the chosen rule: every one of the three is a one-row class, which the
    # entry above already named as the case where every keying scheme collapses onto the same
    # partition. What the backlog has been losing lately is one-row classes.
    #
    # **(27, 32) -> (27, 26) with [#596](https://github.com/aseeber/PyFiji/issues/596), and
    # the streak of agreements ends in the one way this comment predicted.** Four landings
    # running said the gap between the schemes *"needs a class with more than one row"*, and
    # this is one: `ij.plugin.SimpleCommands` has twenty-five backlog rows and spanned seven
    # `(submenu, tier)` keys. `Measure Stack...` was the last row under
    # `Image > Stacks @ specimen-dependent`, so the hub drops to six keys and this rival's
    # residual pairs fall by **six** — every pair that key was in — while the group count
    # does not move at all, because another class still holds the group.
    #
    # The chosen rule pays nothing for the same row: it files `SimpleCommands` by class, so
    # the row was never in a pair to begin with, and `TICKETS` falls by one while this falls
    # by six and holds its group count. **The largest single-landing divergence this
    # comparison has recorded**, and it is the first that is not about a one-row class — it
    # is about the one class that is the opposite of a one-row class.
    assert score(lambda r: (r["submenu"], r["tier"])) == (27, 26)
    # **#326 moves the second rival by two where it moves the first and the chosen rule by
    # one**, which is #306's reading again in a class that spanned *tiers within one submenu*:
    # `(klass, tier)` gave `WindowOrganizer` two keys and both empty at once, so two lines go
    # off against the chosen rule's one. The difference from #306 is that nothing keys back —
    # there is no survivor to fall through to a submenu key — so the residual-pair count falls
    # with it rather than standing still.
    # **[#351](https://github.com/aseeber/PyFiji/issues/351) moves the second rival by one and
    # the chosen rule by one, and leaves the first rival standing still — 64/120 unmoved,
    # 79/17 -> 78/17.** The only entry in this comment where the *first* rival is the one that
    # cannot see a finished ticket, and the reason is one row: `Options...`.
    #
    # `ij.plugin.filter.EDM`'s four rows and `Binary`'s `Options...` share the key
    # `Process ▸ Binary @ invariant`, so the plain `(submenu, tier)` rule keeps that line for a
    # row it never had work in and reports 64 either way. The second rival sends `Options...`
    # to `(Binary, invariant)` because `Binary` spans, so its `Process ▸ Binary @ invariant`
    # line was the four EDM rows alone and goes with them. Both figures are *right* about their
    # own rule; what separates them is whether a group's last row belongs to the class the
    # ticket was about.
    # **[#353](https://github.com/aseeber/PyFiji/issues/353) moves the chosen rule by one and
    # leaves *both* rivals standing still** — 64/120 and 78/17 unmoved against `TICKETS`
    # 90 → 89. That is the strongest entry this comment has, and it is the `measures` clause
    # finally doing what it was added for: `ij.plugin.Binner`'s one row does not span, so both
    # rivals — for a class that is not in `spanning`, the second rule *is* the first — file it
    # under `Image ▸ Transform @ specimen-dependent`, a group four other backlog classes are
    # still in. Both therefore report a queue that has not shrunk, over a ticket that is
    # finished. Neither is wrong about its own rule; what neither can express is a row owing a
    # purpose-built reference of its own, which is the whole property the second clause names.
    # **#372 moves this rival by one and its residual pairs by none — 78/17 -> 77/17.** The
    # class spans, so `(klass, tier)` gave it exactly one key (`(LutLoader, invariant)`, every
    # row being invariant) and finishing every row removes it with nothing to key back to:
    # #303's `Animator` reading exactly, one ticket off and no ticket on. The pairs stand
    # still here where the first rival's fall by one, because a residual pair is a coupling
    # between a class and a **submenu** group and this rule never put this class in one.
    # **#365 moves this rival by two and its residual pairs by one -- 77/17 -> 75/16**, which
    # is the same two-for-one this ticket costs the first rival, and for a different reason.
    # There the two lines were two submenu-and-tier groups; here `Converter` is in
    # `spanning`, so `(klass, tier)` gives it `(Converter, invariant)` **and**
    # `(Converter, specimen-dependent)` -- two keys for one class, #306's defect in the rule
    # that was added to fix #306's defect. Both rivals therefore report two items of work
    # for one method, from opposite directions, and the chosen rule reports one. Nothing
    # keys back, so the pairs fall by one rather than standing still.
    # **#377 moves this rival by one and its residual pairs by none -- 75/16 -> 74/16**, which
    # is #372's signature and the opposite of what the class's shape suggests: `Resizer` is in
    # `spanning`, and because **both** its rows are specimen-dependent, `(klass, tier)` gives
    # it exactly *one* key rather than #365's two. So this rule and the chosen one agree here,
    # while the *first* rival — a plain `(submenu, tier)` — cannot see the ticket at all. Three
    # entries, three different disagreements, from one two-row class.
    # **#370 moves this rival by one and its residual pairs by none -- 74/16 -> 73/16**, the same
    # signature on a class whose two rows are both *invariant*: `HyperStackMaker` is in
    # `spanning`, so `(klass, tier)` gives it one key here too, and this rule and the chosen one
    # agree while the first rival stays at 61. What separates it from #377 is which clause earned
    # the ticket -- that class spans **and** measures, this one only spans -- and neither rival
    # can express that difference, which is what keying on the class buys.
    # **#391 moves this rival by one and its residual pairs by none -- 73/16 -> 72/16**, a
    # third consecutive entry with that signature: `StackReverser` is in `spanning` and both
    # its rows are specimen-dependent, so `(klass, tier)` gives it one key here too, and this
    # rule and the chosen one agree while the first rival stays at 61. Three classes, one
    # signature -- so the disagreement this rival is kept for is still #365's tier split
    # alone, and nothing since has produced a second.
    # **#393 moves this rival by one and its residual pairs by none -- 72/16 -> 71/16**, a
    # fourth consecutive entry with that signature and a fourth class producing it:
    # `SubstackMaker` is in `spanning` and both its rows are invariant, so `(klass, tier)`
    # gives it one key here too, and this rule and the chosen one agree while the first rival
    # stays at 61. Four classes, one signature -- the disagreement this rival is kept for is
    # still #365's tier split alone.
    # **#406 moves this rival by one and its residual pairs by none -- 71/16 -> 70/16**, a
    # fifth consecutive entry with that signature and **the first produced by a class that is
    # in neither `spanning` nor `measuring`**: `ij.plugin.frame.LineWidthAdjuster` backs one
    # row, so this rival and the chosen rule both key it on `(submenu, tier)` and they agree
    # trivially. That is worth recording precisely because the four entries above do not say
    # it: each of those is a spanning class where the agreement had to be argued, and four
    # consecutive entries of one shape is exactly when a reader starts taking the shape for
    # the rule. This one is the null case and it moves the same number.
    # **#412 moves this rival by TWO and its residual pairs by one -- 70/16 -> 68/15**, the
    # first entry in this block where either number moves by anything but one, and the first
    # where the residual moves at all. `ij.plugin.filter.Binary` is in `spanning` and its nine
    # rows are **eight specimen-dependent and one invariant**, so `(klass, tier)` splits them
    # into two keys where the chosen rule keys all nine on the class — the same disagreement
    # #365's `Converter` produced and the only other instance of it. So the five consecutive
    # entries above, all at one-and-none, were five classes whose rows shared a tier; this is
    # what the rival is actually kept for, and it has now fired twice in eighty tickets.
    # **#352 moves this rival by TWO and its residual pairs by one -- 68/15 -> 66/14**, the
    # second entry to move either by more than one and the first to do it **without a class
    # being discharged**. `ij.plugin.FFT` is in `spanning` before the commit and not after, and
    # its two backlog rows sat at **different tiers** -- `FFT` specimen-dependent and
    # `FFT Options...` invariant --
    # so `(klass, tier)` was holding it as two keys where the chosen rule held one. Paying the
    # transform emptied one of those keys and dropped the class out of `spanning` entirely, so
    # both of the rival's keys go and the survivor re-keys onto a submenu pair that already
    # existed. Third firing of the disagreement this rival is kept for, in eighty tickets.
    # **#337 moves this rival by one and its residual pairs by none -- 66/14 -> 65/14**, which
    # is the agreement case: `ij.plugin.ImagesToStack` backs one backlog row, so it is not in
    # `spanning`, so this rule keys the row by its submenu exactly as the chosen one does and
    # both counts fall by one. Every entry above is a disagreement; this is the first to record
    # what the rival looks like when there is nothing to disagree about, which is what makes
    # the three firings above it measurable at all.
    # **[#433](https://github.com/aseeber/PyFiji/issues/433) fires the disagreement a fourth
    # time -- 65/14 -> 63/13**, and it is `ij.plugin.filter.Binary`'s case exactly:
    # `ij.plugin.filter.Shadows` is in `spanning`, its nine rows are **eight
    # specimen-dependent and one invariant**, so `(klass, tier)` was holding two keys where
    # the chosen rule holds one, and both empty together against the chosen rule's one. Two
    # off the item count, one off the residual. Fourth firing in ninety-odd tickets, and the
    # third where the split is a class discharged across two tiers -- #365's `Converter` and
    # #412's `Binary` are the other two -- rather than #352's class leaving `spanning`.
    # **[#427](https://github.com/aseeber/PyFiji/issues/427) is the agreement case again --
    # 63/13 -> 62/13**, one off the item count and none off the residual, which is #337's
    # signature and *not* the entry above it. `ij.plugin.filter.Filters` **is** in
    # `spanning`, so this rival keys its rows on the class exactly as the chosen rule does;
    # what saves it here is that all six rows are at one tier, so `(klass, tier)` is one key
    # rather than two. This rival only ever disagrees on a class that spans **tiers**, and
    # the class that has just landed spans **submenus** — which is the axis the *first*
    # rival, `(submenu, tier)`, is blind to. So the two most recent entries fail the two
    # rivals on the two different axes, one each, and neither failure is visible in the
    # other's numbers.
    # **#426 moves this rival by one and its residual pairs by none -- 62/13 -> 61/13**,
    # back to the ordinary signature after two entries that broke it. `ij.plugin.filter
    # .Filler` is in `spanning` and all five of its rows are **specimen-dependent**, so
    # `(klass, tier)` makes one key of them exactly as the chosen rule does and the two
    # agree without argument. That is the sixth entry of this shape and the first since the
    # two that moved by two, which is the contrast worth keeping: this rival only diverges
    # when a spanning class's rows straddle a tier, and #412's `Binary` and #352's `FFT` are
    # still the only two that ever have.
    # **[#432](https://github.com/aseeber/PyFiji/issues/432) is #337's agreement signature
    # again -- 61/13 -> 60/13**, one off the item count and none off the residual, and it
    # agrees for the *opposite* reason to the entry above. `ij.plugin.filter.SaltAndPepper`
    # is **not** in `spanning` — one row spans nothing — so this rival falls through to
    # `(submenu, tier)` and keys the row by `Process > Noise @ specimen-dependent`, which
    # that row is the last of. The chosen rule keys it by the class, on the `measures` clause
    # that neither rival models at all. Two different keys, one item each, both emptied by
    # one row: this rival is blind to the reason the ticket exists and gets the count right
    # anyway, which is the failure mode a count cannot show and is why the entry says so.
    # **[#379](https://github.com/aseeber/PyFiji/issues/379) is that same signature one
    # landing later -- 60/13 -> 59/13**, and the repeat is the point. `ij.plugin.Scaler` is
    # not in `spanning` either, so this rival falls through to `(submenu, tier)` and keys the
    # row by `Image @ specimen-dependent`, which that row is the last of; the chosen rule
    # keys it by the class on the `measures` clause. Two one-row classes in a row, two
    # different keys, the right count both times and the right *reason* neither time — which
    # is the general shape of this rival's failure and could not be stated from one instance.
    # **[#411](https://github.com/aseeber/PyFiji/issues/411) is that signature a third time
    # -- 59/13 -> 58/13.** `ij.plugin.filter.BackgroundSubtracter` is not in `spanning`
    # either, so this rival keys the row by `Process @ specimen-dependent`, which that row is
    # the last of. Three one-row classes running, three different submenu keys, the right
    # count every time and the right reason none of them -- and the third is what turns
    # *"could not be stated from one instance"* into a settled reading: this rival's count is
    # correct on exactly the tickets whose reason it cannot see.
    # **[#371](https://github.com/aseeber/PyFiji/issues/371) is that signature a fourth time
    # -- 58/13 -> 57/13**, and the fourth adds the one variable the other three held fixed.
    # `ij.plugin.LUT_Editor` is not in `spanning` either, so this rival keys the row by
    # `Image > Color @ specimen-dependent`, which that row is the last of; the chosen rule
    # keys it by the class on the `measures` clause. What is different is *why* it was the
    # last: #432's, #379's and #411's keys each held one row because that class was the only
    # thing ever in them, and this one held one row because a **different ticket** emptied it
    # a landing earlier. The rival gets the count right there too — so the reading above is
    # unchanged and is now known to survive a key whose history it also cannot see.
    # **[#495](https://github.com/aseeber/PyFiji/issues/495) is that signature a fifth time
    # -- 57/13 -> 56/13**, and the fifth is the first where the emptied key belongs to a class
    # that still has a row in the backlog. `ij.plugin.Compiler` is not in `spanning`, so this
    # rival keys its remaining row by `Edit > Options @ invariant`, which is not empty; the
    # chosen rule keys it by the class on the `measures` clause and finds the class's own key
    # gone. The rival gets the count right a fifth time and for a fifth reason it cannot see —
    # which is the reading the four entries above settled, holding now against a key the
    # *class* outlived.
    # **[#502](https://github.com/aseeber/PyFiji/issues/502) breaks the signature -- 56/13
    # -> 52/11**, and it is the first landing in this comment where this rival moves by
    # **four** against the chosen rule's one, and the first where its second number moves at
    # all. The cause is the one thing a `spans`-keyed rule is most sensitive to: two classes
    # *stop* spanning.
    #
    # `ij.plugin.filter.Printer` spanned `File @ invariant` and `File @ (not measured)`;
    # `ij.plugin.Profiler` spanned `Analyze` and `Edit > Options`. #502 moved one row of each
    # onto `runs`, so each is left with one group, `spans` stops firing for both, and under
    # this rival **each class's remaining row falls back to a submenu key that already
    # exists** -- two class keys emptied and two more merged away, where the chosen rule
    # keyed those survivors by class on the `measures` clause or kept them where they were.
    # `Process > FFT @ invariant` is the fifth key and it empties under both rules.
    #
    # So the five entries above read *this rival's count is correct on exactly the tickets
    # whose reason it cannot see*, and the condition that held them was that nothing had
    # changed a class's `spans` reading. That is the variable this landing moves, and the
    # rival's answer is wrong by three the moment it does.
    # **(52, 11) -> (50, 10) with [#508](https://github.com/aseeber/PyFiji/issues/508)**, and
    # it is the paragraph above happening again to the same clause. `ij.plugin.filter.Analyzer`
    # stops spanning — `Measure` ran, so its remaining row is one submenu's — and this rival
    # therefore loses **both** of the `(klass, tier)` keys it had given the class and gains
    # nothing, because `Set Measurements...` falls into an `Analyze @ invariant` key that
    # already exists. The chosen rule moved by one over the same event.
    #
    # Two keys for one dissolving class is the mirror of #326's *two keys emptying at once*
    # entry below: there a class spanned tiers inside one submenu and both keys went when the
    # rows did; here a class spanned submenus and both keys go when it stops spanning, with a
    # row still in the backlog. A rule that keys on a property of the class rather than of the
    # row answers a different question every time that property moves.
    #
    # **(50, 10) -> (47, 9) with [#509](https://github.com/aseeber/PyFiji/issues/509)**, and
    # the residue falls by one where the chosen rule's falls by none. The key the residue
    # loses is `ij.plugin.GelAnalyzer @ invariant`: that class spanned nothing, so this rival
    # keyed its four rows by submenu exactly as the chosen rule did, and all four landed. What
    # separates the two numbers is `ij.plugin.StackInserter`, which this rival also keyed by
    # submenu -- so the three keys it loses are the three groups that emptied, and the one
    # residual pair is the `Analyze > Gels` group's internal pairing going with it.
    # **(47, 9) -> (46, 7) with [#517](https://github.com/aseeber/PyFiji/issues/517)**, one
    # key and two pairs against the first rival's one and three. The key is the same
    # `File @ specimen-dependent` group emptying; the pair counts differ because this rival
    # keys `ij.plugin.Commands` by **class** -- `Commands` is in `spanning` -- so `Save`'s
    # pairings with `Quit` and the two other `Commands` rows were already inside one key here
    # and are not residual at all. One row leaving moves the two rivals by different amounts
    # for the first time in this comment, and the difference is exactly the hybrid's own rule
    # doing what it was chosen to do.
    # **(46, 7) -> (45, 6) with [#518](https://github.com/aseeber/PyFiji/issues/518)**, one
    # key and one pair, against the first rival's one and one — the two rivals agreeing on
    # both numbers for the first time since #509. The key is `Process > Math @ invariant`
    # emptying, and they agree because `ij.plugin.filter.ImageMath` is **not** in `spanning`:
    # all nineteen of its rows are in one submenu, so this rival keys it by submenu exactly
    # as the chosen rule does and there is nothing for the hybrid's class rule to do.
    # `Measure Overlay` moves neither number for either rival, because
    # `ij.plugin.OverlayCommands` keeps four rows in the group it leaves.
    #
    # So the one event that separated the two rivals two tickets ago — a class in `spanning`
    # losing a row — is absent here, and the agreement is evidence about the event rather
    # than about the rules: these two numbers coincide whenever the landing is on a class
    # that sits in one submenu, which is most of them.
    # **(45, 6) -> (44, 6) with [#525](https://github.com/aseeber/PyFiji/issues/525)**, one
    # key and **no** pair, against the first rival's one and no pair — the two rivals agreeing
    # a second time running, and for the same reason as the entry above: neither
    # `ij.plugin.RoiEnlarger` nor `ij.plugin.filter.ImageProperties` is in `spanning`, so both
    # rivals key both rows by submenu exactly as the chosen rule does.
    #
    # The residual *pair* count holding at 6 is the half worth stating. `Enlarge...` empties
    # `Edit > Selection @ invariant` under every rule here, so it contributes no pairing
    # anywhere; `Properties...` leaves `Image @ invariant` with `Show Info...` alone, and a
    # key of one row has no internal pairs. **A landing can take a key out and change no
    # pairing at all**, which the entries above have shown for the chosen rule and not yet
    # for this one.
    # **(44, 6) -> (43, 6) with [#527](https://github.com/aseeber/PyFiji/issues/527)**, one
    # key and **no** pair, against the first rival's one and no pair — a third consecutive
    # agreement, and the reason is the entry above's for a third time: `ij.plugin.Clipboard`
    # is not in `spanning`, so every rule here keys its one row by submenu and the hybrid's
    # class rule has nothing to do.
    #
    # Three in a row is enough to say what the pair of entries above was circling. The two
    # rivals can only disagree when a `spanning` class loses a row, and the last landing of
    # that shape was #517's. Everything since has been a one-submenu class, so these numbers
    # have stopped being evidence about the rules and are evidence about the backlog's
    # remaining shape — which is a reason to keep them rather than to retire them, since the
    # day they come apart is the day a `spanning` class moves again.
    # **(43, 6) -> (42, 6) with [#528](https://github.com/aseeber/PyFiji/issues/528)**, one
    # key and **no** pair, against the first rival's one and no pair — a fourth consecutive
    # agreement, for the entry above's reason a fourth time: neither `ij.plugin.TextWriter`
    # nor `ij.plugin.TextFileReader` is in `spanning`, so every rule here keys both rows by
    # submenu. The residual pair count holds at 6 because the key that empties held one row
    # and the key that survives (`File > Import @ invariant`) is `ij.plugin.URLOpener`'s —
    # a class whose pairings this landing does not touch.
    # **(42, 6) -> (40, 5) with [#526](https://github.com/aseeber/PyFiji/issues/526)**, and
    # **two** keys for one row is the largest step this rival has taken on a single-row
    # landing. The reason is the separation the entry above records: the class leaves
    # `spanning`, so its two class keys are both replaced by one submenu key its three
    # survivors already share. A rule keyed on a class's *span* can therefore move by more
    # than the rows that moved, which is exactly the property the chosen rule was chosen to
    # avoid — and it is the first time the rivals have differed from it by a figure rather
    # than by an argument.
    # **(40, 5) -> (39, 5) with [#539](https://github.com/aseeber/PyFiji/issues/539)**, one
    # key for two rows and the pair count unmoved. `ij.gui.RoiDefaultsDialog` is in
    # `spanning` and its two rows are one label, so under this rival they sat in one
    # `(klass, tier)` key and that key empties — where the entry above saw a spanning class
    # lose *two* keys for one row. The two landings together are this rival's range on the
    # same event: a spanning class can cost it two keys or one, depending on whether its
    # survivors re-key, and the chosen rule moved by one both times.
    # **(37, 5) -> (36, 5) with [#556](https://github.com/aseeber/PyFiji/issues/556)**, one
    # key for **two** rows, and this rival matches the chosen rule exactly for the first
    # time across a multi-row landing. Neither freed row's class is in `spanning`
    # (`RankFilters` has one backlog row and `ImageMath`'s two sit in one submenu), so both
    # fall through to the `(submenu, tier)` arm and the rival *is* the chosen rule on this
    # commit. The range this ledger records for the rival -- two keys, one key, now one key
    # for two rows -- is therefore a range over the **classes** a landing touches and not
    # over its size.
    # **(36, 5) -> (34, 4) with [#554](https://github.com/aseeber/PyFiji/issues/554)**,
    # **two** keys and one pair for three rows, where the chosen rule loses one key — the
    # largest disagreement this rival has had since #365 and the same mechanism.
    # `ij.plugin.frame.ContrastAdjuster` is in `spanning`, so `(klass, tier)` gives it
    # `(ContrastAdjuster, invariant)` **and** `(ContrastAdjuster, specimen-dependent)` —
    # two keys for one class, #306's defect in the clause that was added to fix #306's
    # defect — and both empty at once. The chosen rule gives it one key and loses one.
    #
    # So the rival reports two items of work for one window, and that is the sharpest case
    # this ledger has of the clause overcounting: #365's `Converter` at least had seven rows
    # behind its two keys, and this has three rows behind two keys of a class whose three
    # menu entries are **one object re-titled** (`ContrastAdjuster.java:68-75`). A rule keyed
    # on `(class, tier)` cannot be right about a class whose rows differ by tier and not by
    # work.
    # **(34, 4) -> (33, 4) with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one
    # key and no pair for one label on two paths, which is the rival **agreeing** with the
    # chosen rule for the first time since #556. `ij.plugin.frame.ThresholdAdjuster` is in
    # `spanning` and its two backlog rows are the same label at the same tier, so
    # `(klass, tier)` gives it exactly one key where #554's class got two — the clause
    # overcounts a class whose rows differ by *tier* and not one whose rows differ by *path*.
    # Two consecutive landings on one AWT superclass, and the rival was wrong about the first
    # and right about the second for a reason neither landing chose.
    # **(33, 4) -> (32, 4) with [#562](https://github.com/aseeber/PyFiji/issues/562)**, one
    # key and no pair for two rows, and the rival agrees with the chosen rule a second
    # consecutive time — by a route that is the *mirror* of the clause it was built on.
    # `ij.plugin.filter.Convolver` is **not** in `spanning`, so this rival keys it by
    # submenu and loses `Process > Filters @ specimen-dependent`, while the chosen rule
    # keys it by class and loses `(class, Convolver)`: two different keys, one count each,
    # and the two rules land on the same number for opposite reasons. The pair census is
    # blind to that, which is the same blindness `span_only` above *is not* — and the pair
    # of assertions reading one landing in opposite directions is the whole argument for
    # keeping both.
    # **(32, 4) -> (31, 4) with [#570](https://github.com/aseeber/PyFiji/issues/570)**, one
    # key and no pair for one row, and the rival agrees with the chosen rule a **third**
    # consecutive time -- by #562's route and with its mirror image removed.
    # `ij.plugin.Profiler` is not in `spanning`, so this rival keys it by submenu and loses
    # `Analyze @ specimen-dependent`, while the chosen rule keys it by class and loses
    # `(class, Profiler)`. #562's entry above records exactly that split as *two different
    # keys, one count each*; here the submenu key **also** has nobody left in it, so the two
    # rules lose the same row off two keys that both die. The count is the same for a third
    # landing and the reason is new again.
    assert score(lambda r: (r["klass"], r["tier"]) if r["klass"] in spanning
    # **(31, 4) -> (30, 4) with [#578](https://github.com/aseeber/PyFiji/issues/578)**, one
    # key and no pair for one row, and the rival agrees with the chosen rule a **fourth**
    # consecutive time by the same route the third took: `ij.plugin.filter.ImageMath` is
    # not in `spanning`, so this rival keys it by submenu and loses
    # `Process @ specimen-dependent`, while the chosen rule keys it by class. Both keys
    # die, so the count falls by one on both sides and the split stays invisible.
    #
    # Four landings, four agreements, and the reason has now repeated: two of the four are
    # *the submenu key also empties*. That is the first repeat this ledger has, and it is
    # what the ninth and tenth `span_only` entries say from the other side — a class
    # finishing its last submenu row makes every rule here agree, whatever it keys on.
    #
    # **(30, 4) -> (29, 4) with [#580](https://github.com/aseeber/PyFiji/issues/580)**, one
    # key and no pair for one row, and the rival agrees a **fifth** consecutive time — by
    # the one route that is not a coincidence. `ij.plugin.HyperStackConverter` is in neither
    # `spanning` nor `measuring`, so this rival and the chosen rule key its row by the
    # **same** key (`Image > Hyperstacks @ invariant`) rather than by two keys that happen
    # to die together. The four above were agreements despite a split; this is agreement
    # because there is no split, which is what every rule here does with an invariant
    # one-row class.
    #
    # **(29, 4) -> (28, 4) with [#579](https://github.com/aseeber/PyFiji/issues/579)**, one
    # key and no pair for one row, and the rival agrees a **sixth** consecutive time — back
    # by the route the third, fourth and fifth took rather than the entry above's.
    # `ij.plugin.StackPlotter` is not in `spanning` (one row, one submenu), so this rival
    # keys it by submenu and loses `Image > Stacks > Tools  @ specimen-dependent`, while the
    # chosen rule keys it by class — `measuring` fires on a specimen-dependent cell — and
    # loses `(class, StackPlotter)`. Two different keys, one count each, and the submenu key
    # also empties, so the two agree for #570's reason and not for #580's.
    #
    # **(28, 4) -> (27, 4) with [#588](https://github.com/aseeber/PyFiji/issues/588)**, one
    # key and no pair for one row, and the rival agrees a **seventh** consecutive time — by
    # #580's route rather than the entry above's. `ij.plugin.frame.Fitter` is in neither
    # `spanning` nor `measuring` (one row, and an invariant cell whose only key is `wins`),
    # so this rival and the chosen rule key its row by the **same** key,
    # `Analyze > Tools @ invariant`. That is the second time an invariant one-row class has
    # produced agreement-because-there-is-no-split, and the two are worth reading together:
    # #580's cell was invariant and so is this one, which is the term `measuring` reads.
    #
    # **(27, 4) -> (26, 4) with [#589](https://github.com/aseeber/PyFiji/issues/589)**,
    # one key and no pair for one row, and the rival agrees a **seventh** consecutive
    # time -- back by #580's route rather than the entry above's. `ij.plugin.AboutBox`
    # is in neither `spanning` nor `measuring` (one row, one submenu, and a cell that is
    # identical on both specimens), so this rival and the chosen rule key its row by the
    # **same** key, `Help @ invariant`, and there is no split to be invisible.
    #
    # Seven agreements, and the ledger above now has both causes twice over. The honest
    # reading is the one #580's entry reached: these rules differ only on classes with
    # more than one backlog row, and the backlog has been losing one-row classes.
    #
    # **(26, 4) -> (25, 3) with [#596](https://github.com/aseeber/PyFiji/issues/596)**, and
    # the agreement streak ends at seven — on a class with twenty-five backlog rows, which
    # is exactly the case the three entries above named as the one that would end it. This
    # rival sends `ij.plugin.SimpleCommands` to `(klass, tier)` because the class spans, so
    # it held two keys for it, and `Measure Stack...` was the last `specimen-dependent` row:
    # one key goes and one pair with it.
    #
    # **The same row costs the first rival six pairs and this one one**, which is the
    # clearest measurement either ledger has of what promoting a spanning class buys. The
    # hub's seven `(submenu, tier)` keys collapse to two `(klass, tier)` keys, so a row that
    # empties a key costs `C(7,2) - C(6,2) = 6` pairs there and `C(2,2) - C(1,2) = 1` here.
    # The chosen rule pays nothing at all, for the reason its own assertion below gives.
    #
    # **(25, 3) -> (24, 3) with [#597](https://github.com/aseeber/PyFiji/issues/597)**, one
    # key and **no pair**, and the rival agrees with the chosen rule again. The route is new
    # to this ledger: `ij.plugin.frame.Recorder` is not in `spanning`, so this rival keys it
    # by submenu -- and so does the chosen rule, for the same reason -- so for once the two
    # lose the *same key* rather than landing on the same number off two different ones.
    # Every agreement above this line was arithmetic; this one is identity, which is the
    # degenerate case the pair census was built to be able to tell from the others and the
    # first time it has had one.
                 else (r["submenu"], r["tier"])) == (24, 3)
    assert score(lambda r: command_survey.ticket_key(r, spanning, measuring)) == (TICKETS, 0)


# ---------------------------------------------------------------------------
# 8b. What #74's mutation pass found missing
# ---------------------------------------------------------------------------
# ADR 0014 keeps the mutation pass **per batch** over the shared plumbing rather than per
# row, and #74 is the batch it named: a props parser, a `plugins.config` parser, an
# insertion-order rule, and a label-keyed table whose keys carry load-bearing trailing spaces.
# **21 mutants, 14 killed by the suite as it stood, 6 survivors, all now dead.** The props
# parser killed all eight of its own, which is what a parser tested against 378 measured
# entries should do; every survivor was in the other three.
#
# **Five of the six could not change an answer on this install**, which is the finding #68 and
# #69 each made and is worth stating rather than papering over:
#
#   * `addOrdered`'s `start = addPluginSeparatorIfNeeded(menu)`, and the remembered index that
#     method returns. `addOrdered` has exactly **two** live callers here, both inserting into
#     `Plugins ▸ wrmtrck` — created empty by the loose-class scan, so `start` is 0 and the
#     mutant *is* the transcription. Two mutants, one cause.
#   * `<` rather than `<=` in the same loop, which needs two equal labels in one sorted region
#     and this install has none.
#   * `if (s.length()>=3)` in `installJarPlugins`' line filter. Reachable — the blank lines in
#     `TrakEM2_Archipelago`'s GPL header take it — and unable to change a row, because
#     `installJarPlugin` returns on a line with no quote in it.
#   * `addPluginItem`'s `if (lastComma<=0) return`, where `<= 0` and `< 0` agree on all 398 of
#     the install's lines.
#
# So three of the four tests below build the case ij1 has and somebody's `plugins/` folder does
# not, and the fourth counts what reaches the filter rather than asserting the line that cannot
# matter — `CONTEXT.md`'s thirty-ninth caution is to *name* a redundant line, not assert it.
#
# **The sixth was a real gap, and it is closed in
# `test_every_row_fijis_bar_has_pyfiji_builds_bar_the_seven` rather than here.** Stripping a jar
# row's label before keying the command table takes `TurboReg ` out of the table and leaves the
# row on screen: the tree is byte-identical, 31 trailing-space keys become 30, and the row goes
# silent. Every test stayed green because the jar rows exist only at tier 3 and no tier-3 test
# asked whether a row still *answered* — which is precisely the hole #74's tree-wide partition
# exists to close, so the fix belongs beside the partition and not in this section.


def test_add_ordered_starts_at_the_separator_and_insists_on_less_than(monkeypatch):
    """`Menus.addOrdered`, `:715-725`, against a menu built to exercise it.

    **This install cannot.** Both live calls insert into an empty submenu, so
    `addPluginSeparatorIfNeeded` returns 0, and a mutant that started at 0 unconditionally
    produced a byte-identical tree and a byte-identical command table. The rule is a
    transcription with a citation, so the honest answer is to build the case ij1 has and
    somebody's `plugins/` folder does not.

    Two claims, and they are the two mutants that survived:

      * **the sorted region starts at the separator.** `Zebra` sorts before `apple` in
        `String.compareTo` (upper case is 0x5A, lower 0x61), so a version starting at 0 would
        insert it at index 0 — *above* the props rows the separator exists to protect.
      * **`<` and not `<=`.** With a label equal to one already there, ij1 walks past and
        appends, so the newcomer lands **after** its twin rather than before it.
    """
    prefs.reset()
    menu = menus.Menu("Demo")
    for label in ("props one", "props two"):
        menu.add(menus.MenuItem(label))
    # `menuSeparators` is created one line before `installPlugins` and nulled after
    # (`:257`, `:261`), which is what makes the separator index exist at all — outside that
    # window `addPluginSeparatorIfNeeded` returns 0 and this rule has nothing to protect. Set
    # here the way `add_menu_bar` sets it, because there is no other way in and the state is
    # exactly what is under test.
    monkeypatch.setattr(menus, "_menu_separators", {})
    first = menus.MenuItem("Zebra")
    menus.add_ordered(menu, first)
    assert [i.label for i in menu.items] == [
        "props one", "props two", "-", "Zebra"], "the separator went in first"
    menus.add_ordered(menu, menus.MenuItem("apple"))
    # `Zebra` < `apple` in `String.compareTo`, so `apple` appends rather than displacing it.
    assert [i.label for i in menu.items][-2:] == ["Zebra", "apple"]

    # **The equal case, asserted on identity and not on the labels.** Two rows called `Zebra`
    # read the same either way round, which is why the `<=` mutant survived a version of this
    # test that compared label lists: what distinguishes them is *which object* moved. `<`
    # declines the equal row, so the walk continues to `apple` and the newcomer lands after
    # its twin; `<=` would put it in front.
    twin = menus.MenuItem("Zebra")
    menus.add_ordered(menu, twin)
    assert [i.label for i in menu.items] == [
        "props one", "props two", "-", "Zebra", "Zebra", "apple"]
    assert menu.items[3] is first and menu.items[4] is twin
    prefs.reset()


def test_the_config_line_filter_is_menus_own_and_drops_398_lines_to_384_rows(monkeypatch):
    """`installJarPlugins`' `s.length()>=3 && !s.startsWith("#")` (`:749`), counted here.

    `tools/jar_plugins.py --check` asserts these numbers too and asserts them about **its
    own** reader; this asserts them about `ij1/menus.py`, which is the code that draws the
    rows. The two agreeing is the point of having both.

    The `>= 3` half cannot change a row — a blank line reaching `installJarPlugin` returns
    at `s.indexOf('"') == -1` — so what is asserted is the count of lines that get that far,
    which is a number this repo already reconciles: **398 lines, 14 of them `"-"`, 384 named
    rows**.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — the config lines are the install's")
    lines = []
    real = menus.install_jar_plugin

    def spy(jar, s):
        lines.append(s)
        return real(jar, s)

    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    monkeypatch.setattr(menus, "install_jar_plugin", spy)
    menus.menu_bar()
    gained = drifted_rows().gained
    assert len(lines) == FIJI_CONFIG_ROWS + FIJI_CONFIG_SEPARATORS + len(gained), (
        f"{len(gained)} row(s) arrived after the walk: {[r.label for r in gained]}")
    assert all(len(s) >= 3 and not s.startswith("#") for s in lines)
    # A separator line is `Plugins>Image5D, "-"` and not a bare `"-"`: `installJarPlugin`
    # slices from the **first quote** (`:793-795`) and hands that to `addPluginItem`, whose
    # `startswith('"-"')` is what recognises it. So the count is over the sliced text, which
    # is the only form either method ever sees.
    quoted = [s[s.find('"'):] for s in lines if '"' in s]
    assert len([s for s in quoted
                if s.startswith('"-"')]) == FIJI_CONFIG_SEPARATORS
    prefs.reset()


def test_a_config_line_whose_only_comma_is_first_adds_nothing():
    """`addPluginItem`'s `if (lastComma<=0) return` (`:523-525`) — the `0` half.

    `<= 0` and `< 0` agree on all 398 of the install's lines, so the mutant survived
    everything. What separates them is a line whose only comma is at index 0: ij1 declines
    it, where `< 0` would take `label = s[1:-1]` off a one-character slice and register a
    row named after nothing.

    Three shapes, so the guard is asserted rather than the one case that reaches it.
    """
    assert menus.parse_plugin_item(",ij.plugin.Foo") is None
    assert menus.parse_plugin_item("no comma at all") is None
    # And the shape that *does* parse, so the test says what the guard is protecting.
    assert menus.parse_plugin_item('"Label",ij.plugin.Foo') == ("Label", "", False,
                                                                "ij.plugin.Foo")


# ===========================================================================
# 9. The seven rows Fiji adds after ij1 has finished (#76)
# ===========================================================================
#
# The mechanisms themselves are exercised in `tests/test_fiji_hooks.py`, at ADR 0017's
# first and second tiers, against jars those tests write. What lives here is the one thing
# only the install can say: **which rows come out, and where they sit.** Section 8's
# converse assertion already proves the tree is Fiji's row for row, so these are the
# positive statements a reader of
# [#76](https://github.com/aseeber/PyFiji/issues/76) will come looking for, named rather
# than implied by a diff being empty.


def test_the_five_rows_from_a_jars_config_land_after_ij1s_own(app):
    """TIER 3. The sweep's five rows, and each one's **neighbours** rather than its index.

    Position is the claim worth making: every one of the five sits immediately after the
    last row ij1's `installJarPlugins` put in that submenu and before the separator Fiji's
    bridge adds in front of its own block. That is what
    `DefaultLegacyHooks.addMenuItem` firing on `File ▸ Quit` — ij1's deliberate last row —
    buys, and a sweep that ran *earlier* would put these rows first instead.

    An index would be the same assertion in a form that breaks when an update site adds a
    plugin; `command-inventory.tsv` holds the indices and section 8 compares against them.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    rows, _ = built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    by_menu = collections.defaultdict(list)
    for row in rows:
        parent, _, _ = row["path"].rpartition(" > ")
        by_menu[parent].append(row["label"])

    def around(menu, label, before=1, after=2):
        """`label`'s neighbours in `menu` — the assertion, with no index in it."""
        rows = by_menu[menu]
        at = rows.index(label)
        return rows[at - before:at + after]

    assert around("Plugins > Tracking", "TrackMate") == [
        "ToAST", "TrackMate", "Load a TrackMate file"]
    assert around("Plugins > Tracking", "Manual tracking with TrackMate") == [
        "Load a TrackMate file", "Manual tracking with TrackMate", "-"]
    assert around("File > Import", "N5") == [
        "Bio-Formats (Windowless)", "N5", "-"]
    assert around("File > Open Samples", "Tracks for TrackMate (807K)") == [
        "Sintered Alumina (2.6MB)", "Tracks for TrackMate (807K)", "-"]


def test_the_five_answer_a_click_and_one_of_them_actually_runs(app):
    """TIER 3, and the split is ADR 0018's: four `NotIj1`, one that **runs**.

    `Tracks for TrackMate (807K)` is `ij.plugin.URLOpener("http://fiji.sc/samples/
    FakeTracks.tif")` — an `ij.` class PyFiji has, reached through the same `(\"arg\")`
    parse the other 30 `File ▸ Open Samples` rows take. So the sweep did not only add rows,
    it added a **working** one, and `--check`'s run count went 56 → 57.

    The other four name a class in a jar this project will not transcribe, which is
    `NotIj1` and not `NotBuilt`: nothing is waiting on a ticket.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    assert executer.COMMANDS["Tracks for TrackMate (807K)"][0] is not None
    assert executer.answers("Tracks for TrackMate (807K)")
    for label in ("TrackMate", "Load a TrackMate file", "Manual tracking with TrackMate",
                  "N5"):
        kind, _payload = executer.COMMANDS[label]
        assert kind is executer.NotIj1, (label, kind)


def test_menu_refreshers_two_rows_and_its_two_overrides(app):
    """TIER 3. `Install PlugIn...` in front of `Plugins`' first separator,
    `*recent commands` with `Ctrl+9` at the end of `Plugins ▸ Shortcuts`, and the two
    command-table overrides that share the method with them.

    The overrides are the half nobody had connected to a mechanism: `IJ_Props.txt` gives
    `Compile and Run...` and `Memory & Threads...` ij1 classes, and the running instance's
    table holds `sc.fiji.compat.*` for both. That has been in `command-inventory.tsv` since
    #65 — asserted against the measurement here rather than against the code, so the claim
    is about Fiji and not about the port.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    rows, _ = built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    plugins = [r["label"] for r in rows if r["path"].startswith("Plugins > ")
               and r["path"].count(">") == 1]
    assert plugins[5:8] == ["Install... ", "Install PlugIn...", "-"]

    shortcuts = [r for r in rows if r["path"].startswith("Plugins > Shortcuts > ")]
    assert shortcuts[-1]["label"] == "*recent commands"
    assert shortcuts[-1]["accel"] == "Ctrl+9"

    reference = {r["path"]: r for r in command_survey.reference_rows()}
    for path, want in (("Plugins > Compile and Run...", "sc.fiji.compat.Compile_and_Run"),
                       ("Edit > Options > Memory & Threads...", "sc.fiji.compat.Memory")):
        assert reference[path]["entry"] == want, "the running instance's own table"
        assert reference[path]["props_value"].endswith(
            {"sc.fiji.compat.Compile_and_Run": "ij.plugin.Compiler",
             "sc.fiji.compat.Memory": "ij.plugin.Memory"}[want]), "and what props declared"
        assert menus.get_commands()[reference[path]["label"]] == want


def test_the_extra_jar_loop_three_tickets_credited_is_inert_on_this_install(app):
    """TIER 3, and **the correction this ticket turns on**, asserted rather than argued.

    #68, #71 and #76's own body all recorded the five `jars/` rows as arriving through
    `ij1-patcher`'s `LegacyExtensions.addExtraPlugins`, whose injected loop appends
    `ij.IJ._hooks.handleExtraPluginJars()` to the Vector `installJarPlugins` walks. The
    loop is real; it returns **nothing** here, because the base `LegacyHooks`
    implementation reads `ij1.plugin.dirs` and otherwise `$HOME/.plugins`, no class in the
    install overrides it, and that directory does not exist.

    Two readings say so and neither needs a launch: `Menus.jarFiles` measured **100**, and
    `get_plugins()` fills `_jar_files` with 100 out of `plugins/` alone. If they ever
    disagree, an extra jar has arrived and this ticket's account of the five rows is the
    thing to re-read.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    env = {r["what"]: r["value"]
           for r in command_survey.read_tsv("command-inventory-env.tsv")}
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    prefs.load(WAYFINDER / "ij-prefs-fixture.txt")
    menus.reset_menu_bar()
    menus.setup_plugins_and_macros_paths()
    menus.get_plugins()
    assert len(menus._jar_files) == int(env["Menus.jarFiles size"]) == 100
    assert all(jar.startswith(menus.plugins_path()) for jar in menus._jar_files)
    prefs.reset()


# ------------------------- 10. `SearchBarHacker`, on the install that carries it (#109)


def test_the_accelerator_fiji_takes_away_is_taken_away_here_too(app):
    """TIER 3. The row Fiji leaves unbound, and **its place**, which is the harder half.

    `SearchBarHacker.nullShortcut` removes the item, calls `deleteShortcut()` and inserts it
    back at the same index — so the claim is not just that the accelerator is gone but that
    the row did not move. Asserted by neighbours, for
    [#76](https://github.com/aseeber/PyFiji/issues/76)'s reason: an index would break the day
    an update site adds a row to `Plugins ▸ Utilities`.

    With this the accelerator comparison has nothing allowed for in either direction —
    `command_survey` carries no divergence list at all, so a row that disagreed would fail.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    rows, _ = built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    ref = command_survey.reference_rows(popup=False)
    path = "Plugins > Utilities > Find Commands..."

    assert next(r["accel"] for r in rows if r["path"] == path) == ""
    assert next(r["accel"] for r in ref if r["path"] == path) == ""
    assert command_survey.compare_trees(ref, rows).mismatched == []
    # And PyFiji draws exactly the measurement's accelerator rows — no more, which is the
    # count that moved: it was 58 until this ticket, the 58th being this row.
    assert len([r for r in rows if r["accel"]]) == MEASURED_ACCELERATORS == 57

    def neighbours(source):
        labels = [r["label"] for r in source
                  if r["path"].rpartition(" > ")[0] == "Plugins > Utilities"]
        at = labels.index("Find Commands...")
        return labels[at - 1:at + 2]

    assert neighbours(rows) == neighbours(ref), "removed and re-inserted at the same index"


def test_the_shortcut_table_is_fijis_entry_for_entry_including_the_overwritten_one(app):
    """TIER 3. `Menus.getShortcuts()`, 57 against 57, with **key 76 naming Fiji's row**.

    The second observable, and the one that says who took the key: `addSearchBar` puts
    `"Focus Search Bar"` at 76 with a raw `Hashtable.put`, over the value ij1's `add_item`
    wrote for `Find Commands...`. No ij1 path does that — every other entry in this table
    arrived through `addItem` beside a row that draws it — which is why 76's row draws
    nothing and 76's *label* belongs to a bridge row that draws nothing either.

    So the table is 57 because a value was replaced, not because a row was added; #76's
    `*recent commands` is the entry that made it 57 in the first place.
    """
    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — ADR 0017 §6 keeps this at tier 3")
    built_window(FIJI_APP, WAYFINDER / "ij-prefs-fixture.txt")
    keys = {int(r["code"]): r["label"] for r in shortcut_reference()}

    # Not `MEASURED_ACCELERATORS`, which is coincidentally also 57 and is the count of
    # *rows* carrying a `MenuShortcut` — a different set, differing on exactly this row.
    assert menus.shortcuts() == keys
    assert len(menus.shortcuts()) == len(keys) == 57
    assert menus.shortcuts()[76] == "Focus Search Bar"
    # And the row that label names draws no accelerator of its own, so the table's one
    # entry with no row behind it is Fiji's doing and is reproduced as such.
    assert next(i for i in menus.find_menu("Plugins > Utilities").items
                if i.label == "Focus Search Bar").shortcut == 0

    # **76 is the *only* one of the 57 with nothing drawing it**, counted rather than
    # argued. Two ij1 methods write this table — `add_item` and `install_plugin`, so
    # `addItem` is not the only door — but both write it beside a row carrying the same
    # accelerator. A raw `put` with no row behind it is Fiji's alone.
    drawn = collections.defaultdict(list)

    def collect(menu):
        for item in menu.items:
            if isinstance(item, menus.Menu):
                collect(item)
            elif item.shortcut:
                # `+200` for shift is `add_item`'s own encoding of this table's key space.
                drawn[item.shortcut + (200 if item.shift else 0)].append(item.label)

    for top in menus.menu_bar().menus:
        collect(top)
    assert set(menus.shortcuts()) - set(drawn) == {76}
    assert all(menus.shortcuts()[code] in labels
               for code, labels in drawn.items()), "every other entry names a drawn row"
    prefs.reset()


def test_the_surveys_gated_allowance_is_spent_bare_and_never_with_an_install(app, capsys):
    """Three mutants at once, and the hole they found was **older than this ticket**.

    Nothing in the suite drove `command_survey.report_converse` — every test called
    `compare_trees` and read the `Divergence`, so the reporting on top of it was untested and
    three separate mutations to it survived: spending the gated allowance under `--ijpath`
    too, letting it swallow *every* mismatch, and never reporting a hard mismatch at all. The
    third of those is a pre-existing shape (`if d.mismatched: report.fail(...)`) that this
    ticket only renamed, so the coverage gap predates it.

    Four cases, which is the whole truth table: the gated pair and an ungated one, each with
    and without an install.

    **The assertion is the "drawn differently" line, not `report.failures`.** A bare tree
    under `--ijpath` also fails the missing-row ratchet, so a count of failures is 1 there
    whatever this branch does — and a mutant that never reports a hard mismatch passes a
    `>= 1` check by riding on the ratchet's failure. Naming the line is what makes the four
    cases discriminate.
    """
    rows, _kind = built_window(prefs_file=WAYFINDER / "ij-prefs-fixture.txt")
    path = "Plugins > Utilities > Find Commands..."
    ungated = [dict(r, accel="Ctrl+K") if r["path"] == path else r for r in rows]
    assert command_survey.GATED_WITHOUT_AN_INSTALL == (
        (path, "accelerator", "", "Ctrl+L"),)

    saved = command_survey._IJPATH
    try:
        for ijpath, ours, reported in ((None, rows, False), (None, ungated, True),
                                       ("C:/Utility/Fiji.app", rows, True),
                                       ("C:/Utility/Fiji.app", ungated, True)):
            command_survey._IJPATH = ijpath
            report = command_survey.Report()
            command_survey.report_converse(report, ours, [])
            out = capsys.readouterr().out
            assert ("row(s) drawn differently from Fiji's" in out) is reported, (
                ijpath, reported, out[-400:])
            if not reported:
                assert report.failures == 0, "a shut gate is not a failure"
                assert "NOT asserted without --ijpath" in out, "and it is said out loud"
    finally:
        command_survey._IJPATH = saved
