"""The preferences registry, the file reader, and the rules both encode.

Four tiers that fail differently, so a failure says which kind of claim broke:

  0. **against the running Fiji.** `docs/wayfinder/prefs-reference.txt` is a dump
     of every `Prefs` static field and every effective value after Fiji loaded the
     team's own file (`tools/prefs_reference.js`). It is **parsed**, not quoted:
     `docs/agents/measuring.md`'s rule is that a reference nobody diffs against is
     not evidence, and the whole point of `Bit.loaded` is a claim only this file
     can settle.
  1. **against the fixture.** `docs/wayfinder/ij-prefs-fixture.txt` is the team's
     file with filesystem paths redacted and nothing else changed, so the parser
     meets all 196 keys and every escape. The suite never reads the developer's
     own file — that would make a test machine-dependent, which is the cost ADR
     0011 accepted for the *application* and declined for the tests.
  2. **against ij1's source**, for the rules no measurement reaches: `Integer.decode`'s
     octal branch, `getColor`'s `0xaaa` sentinel, the bracket grammar's function-key
     and invalid cases, and `Bit.loaded` itself.
  3. **against arithmetic**, for the one identity that carries the ticket's finding:
     ij1's default put through one save is exactly the team's `prefs.options`.
"""
from pathlib import Path

import pytest

from pyfiji.ij1 import menus, prefs

DOCS = Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
REFERENCE = DOCS / "prefs-reference.txt"
FIXTURE = DOCS / "ij-prefs-fixture.txt"

#: The value in the team's file, and the subject of tier 3.
TEAM_OPTIONS = 549601296


@pytest.fixture(autouse=True)
def clean():
    prefs.reset()
    yield
    prefs.reset()


def measured():
    """The Fiji dump as a dict. Parsed rather than pasted, so a stale reference
    fails here instead of silently agreeing with itself."""
    rows = {}
    for line in REFERENCE.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        key, _, value = line.partition(": ")
        rows[key] = value
    return rows


# ===========================================================================
# Tier 0 — against the running Fiji
# ===========================================================================

def test_the_reference_is_the_teams_own_fiji():
    m = measured()
    assert m["ijPrefs_size"] == "196"           # the team's file
    assert m["props_own_size"] == "378"         # IJ_Props.txt, inside ij.jar
    assert m["prefs_dir"].endswith(".imagej")


def test_the_two_properties_objects_really_chain():
    """`props = new Properties(ijPrefs)` (`Prefs.java:208`) — the architecture the
    whole module rests on, and it cannot be read off the file.

    `prefs.options` exists only in `IJ_Prefs.txt`, and `getInt` reads `props`; a
    value coming back proves the fallback is live. The reverse does not hold: an
    `IJ_Props.txt` key is invisible to the dotted API, which is why the two
    namespaces are separate rather than one lookup with a prefix.
    """
    m = measured()
    assert m["chain_proof_getInt_prefs.options"] == str(TEAM_OPTIONS)
    assert m["chain_proof_props_getProperty"] == str(TEAM_OPTIONS)
    assert m["dotted_api_sees_props_key"] == "<absent>"


@pytest.mark.parametrize("bit", prefs.OPTIONS_BITS, ids=lambda b: b.name)
def test_every_bit_agrees_with_the_field_fiji_reports(bit):
    """The measurement `Bit.loaded` exists for.

    For a loaded bit, PyFiji's masked value must equal the field. For an unloaded
    one it must equal the *declared* value and ignore the file — and one of the
    four unloaded bits proves the two can differ: `ANTIALIASED_TOOLS` is clear in
    the file and `Prefs.antialiasedTools` is `true`.
    """
    prefs.load(FIXTURE)
    fiji = measured()[f"Prefs.{bit.field.split('.')[1]}"] == "true"
    assert prefs.bit(bit) is fiji, (
        f"{bit.name}: PyFiji says {prefs.bit(bit)}, Fiji reports {fiji}")


def test_the_trap_bit_disagrees_with_the_file_and_that_is_the_point():
    """Without this, `Bit.loaded` could be deleted and every other test would pass:
    the other three unloaded bits happen to agree with the file."""
    prefs.load(FIXTURE)
    in_file = bool(prefs.get(prefs.OPTIONS) & prefs.ANTIALIASED_TOOLS_BIT.mask)
    assert in_file is False
    assert prefs.bit(prefs.ANTIALIASED_TOOLS_BIT) is True
    assert measured()["Prefs.antialiasedTools"] == "true"


def test_the_colours_and_the_menu_size_match_fijis_own_getters():
    prefs.load(FIXTURE)
    m = measured()
    assert _hex(prefs.get(prefs.ROICOLOR)) == m["Roi.getColor"]
    assert _hex(prefs.get(prefs.SHOW_ALL_COLOR)) == m["ImageCanvas.getShowAllColor"]
    assert _hex(prefs.get(prefs.FCOLOR)) == m["Toolbar.getForegroundColor"]
    assert _hex(prefs.get(prefs.BCOLOR)) == m["Toolbar.getBackgroundColor"]
    assert prefs.get(prefs.MENU_SIZE) == int(m["Menus.getFontSize"])
    assert prefs.get(prefs.GUI_SCALE) == float(m["Prefs.getGuiScale"])


def _hex(rgb):
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def test_the_shortcuts_submenu_matches_fijis_ten_rows_less_the_one_an_install_supplies():
    """The only part of `IJ_Prefs.txt` visible in a screenshot: six rows from
    `IJ_Props.txt` and the user's own file's, with accelerators.

    **Nine and not ten as of #68, and the missing one is ij1's own behaviour.**
    `installPlugins` only installs a `plugin<NN>` row whose class starts with `ij.` unless
    the `plugins/` folder listing confirms it (`Menus.java:621-631`), and the team's
    `plugin03` is `*recent commands[9]` on `fiji.util.Recent_Commands`. With no install
    `getPlugins()` returns null, the confirming loop never runs and ij1 drops the row —
    so nine is what ij1 launched from a directory without a `plugins/` shows too.
    #30's `hotkey_rows` drew all four by filtering on the menu code alone and believing
    every row; porting `installPlugins` is what put the check back.
    ([#69](https://github.com/aseeber/PyFiji/issues/69) restores the tenth, from the
    listing.)
    """
    from pyfiji import fiji_menubar
    prefs.load(FIXTURE)
    m = measured()
    items = menus.find_menu("Plugins > Shortcuts").items
    assert len(items) == 9
    assert int(m["shortcuts_item_count"]) == 10        # Fiji's own, with its install
    assert "*recent commands" not in [i.label for i in items]
    for i, item in enumerate(items):
        # The accelerator is a **key code** on the item now, not a suffix on its label
        # (#68), so the rendered column is derived here rather than parsed back out —
        # which is what `ui/main_window._add_row` does with the same two functions.
        if item.shortcut == 0:
            accel = "none"
        else:
            accel = fiji_menubar.accelerator_text(
                menus.shortcut_token(item.shortcut), item.shift)
        assert m[f"shortcuts_item{i}"] == f"{item.label} | shortcut={accel}"


def test_each_hotkey_runs_the_class_fiji_records():
    prefs.load(FIXTURE)
    m = measured()
    for _code, label, _token, _shift, class_name in menus.hotkeys():
        assert m[f"command[{label}]"] == class_name


def test_two_of_the_four_hotkeys_would_be_wrong_without_the_grammar():
    """`[u]` must become Ctrl+U and `[J]` Ctrl+Shift+J. Get the +200 rule wrong and
    the accelerator column is wrong on two of the four rows, which changes the
    popup's measured width by #26's rule."""
    prefs.load(FIXTURE)
    got = {label: (token, shift)
           for _c, label, token, shift, _n in menus.hotkeys()}
    assert got["*Z Project..."] == ("u", False)
    assert got["*Tile"] == ("J", True)
    assert got["*PNG..."] == ("0", False)
    assert got["*recent commands"] == ("9", False)


# ===========================================================================
# Tier 1 — against the fixture
# ===========================================================================

def test_the_fixture_is_the_teams_file_key_for_key():
    prefs.load(FIXTURE)
    assert len(prefs.file_keys()) == int(measured()["ijPrefs_size"]) == 196


def test_the_dotted_and_undotted_split_is_144_and_52():
    """144 keys round-trip on the leading dot alone, through `savePluginPrefs`
    (`Prefs.java:674-680`); the other 52 survive only if a named saver owns them."""
    prefs.load(FIXTURE)
    dotted = [k for k in prefs.file_keys() if k.startswith(".")]
    assert len(dotted) == 144
    assert len(prefs.file_keys()) - len(dotted) == 52


def test_the_escapes_come_back():
    """`roicolor=\\#FFFF00` and `C\\:\\\\fixture` are Properties escapes, not text.
    `split("=")` gets the first one wrong by a character and the second by four."""
    prefs.load(FIXTURE)
    assert prefs.file_value("roicolor") == "#FFFF00"
    assert prefs.file_value("recent00").startswith("C:\\fixture\\")
    assert "\\\\" not in prefs.file_value("recent00")


def test_no_file_found_is_not_an_error_but_a_named_one_missing_is():
    """`loadPrefs` swallows every exception and returns false (`Prefs.java:479-487`),
    so a machine with no Fiji simply runs on defaults — which is what `load()` with
    no argument does when the search finds nothing.

    An *explicit* path is the other case and deliberately diverges: the caller
    named a file, and silently ignoring a typo would hide the whole decision.
    """
    missing = FIXTURE.with_name("no-such-IJ_Prefs.txt")
    assert not missing.exists()
    with pytest.raises(FileNotFoundError):
        prefs.load(missing)
    prefs.reset()
    assert prefs.get(prefs.ROICOLOR) == (255, 255, 0)
    assert prefs.loaded_path() is None


def test_load_after_a_read_raises_rather_than_serving_a_stale_default():
    """ij1 cannot hit this; Python can, because `roi.py` reads at import."""
    prefs.get(prefs.ROICOLOR)
    with pytest.raises(prefs.PrefsLoadedTooLate) as e:
        prefs.load(FIXTURE)
    assert "roicolor" in str(e.value)


def test_the_gui_scale_probe_does_not_trip_its_own_guard():
    """`load` reads `gui.scale` to check it. That read must not make a second
    `load` — after a `reset` — impossible, and must not appear as a consumer."""
    prefs.load(FIXTURE)
    assert prefs.read_log() == ()
    prefs.reset()
    prefs.load(FIXTURE)


def test_a_session_set_beats_the_file():
    prefs.load(FIXTURE)
    assert prefs.get(prefs.MENU_SIZE) == 15
    prefs.set(prefs.MENU_SIZE, 9)
    assert prefs.get(prefs.MENU_SIZE) == 9


def test_the_menu_font_size_reads_the_preference():
    prefs.load(FIXTURE)
    assert menus.menu_font_size() == 15
    prefs.set(prefs.MENU_SIZE, 0)              # "platform default"
    assert menus.menu_font_size() == 13
    prefs.set(prefs.MENU_SIZE, 24)
    assert menus.menu_font_size() == 17        # the Windows ceiling still applies


def test_a_gui_scale_the_ui_cannot_render_refuses_to_load(tmp_path):
    """ADR 0001 pins 1.0 and every size is derived there, so honouring 1.5 would be
    wrong and ignoring it silently would be worse."""
    from pyfiji.ij1.shortfall import NotTranscribed
    p = tmp_path / "IJ_Prefs.txt"
    p.write_text("gui.scale=1.5\n", encoding="latin-1")
    with pytest.raises(NotTranscribed) as e:
        prefs.load(p)
    assert "gui.scale" in str(e.value)
    prefs.reset()
    assert prefs.load(p, strict_gui_scale=False) == p


# ===========================================================================
# Tier 2 — against ij1's source
# ===========================================================================

def test_persistence_is_derived_from_both_ends_existing():
    """The rule as a type, not as a comment. A key with a load and no save cannot
    claim to persist."""
    assert prefs.Key("k", 0, load="a:1", save="b:2").persisted
    assert not prefs.Key("k", 0, load="a:1").persisted
    assert not prefs.Key("k", 0, save="b:2").persisted
    assert not prefs.Key("k", 0).persisted


def test_reading_the_file_needs_a_load_site_as_well_as_a_parser():
    """`read_from_file` is the audit's line in the type: a key ij1 does not load
    cannot be read here, whatever parser it carries."""
    assert prefs.Key("k", 0, load="a:1", parse=prefs.parse_int).read_from_file
    assert not prefs.Key("k", 0, parse=prefs.parse_int).read_from_file
    assert not prefs.Key("k", 0, load="a:1").read_from_file
    assert not prefs.DO_SCALING.read_from_file      # load commented out in ij1


def test_the_read_keys_are_the_thirteen_the_decisions_name():
    """ADR 0011 decision 2's list, six at first, seven with #61's `dir.image`, twelve with
    #93, thirteen with #122's `precision`.

    The seventh is the folder `File ▸ Open...` opens on, and it is the first read key whose
    value is **one teammate's own path** — which is why the ADR's amendment spells out that it
    is read and never written, and why #61's measurement records the real value only as a
    length.

    The last five are `File ▸ New ▸ Image...`'s, and they are the first **group** here: a whole
    dialog's state round-tripping, read by `NewImage`'s static field initialisers
    (`NewImage.java:26-30`) and written by `Prefs.java:520`. They are also the first read keys
    whose *timing* is `CLASS_LOAD` for a reason that is observable — the fields initialise once,
    so an edit to `IJ_Prefs.txt` changes nothing until the JVM restarts.

    The thirteenth is `precision`, and it is the first read key that decides the **bytes of a
    file PyFiji writes** through arithmetic rather than through a layout choice: it is
    `Analyzer.precision`'s static initialiser (`Analyzer.java:42`), which
    `ResultsTable.init` raises a new table to *if it is higher* than 3 — so a file saying 5
    puts five decimals in every fractional cell of a saved CSV and a file saying 1 changes
    nothing. It said *"the first with no PyFiji class behind it: there is no `Analyzer`, so
    the key **is** the initialiser"* from #122 until
    [#327](https://github.com/aseeber/PyFiji/issues/327) built one. It is the initialiser's
    **input** now, `analyzer.precision` is the field, and the difference is observable:
    `Analyzer.setPrecision` moves that field at run time, so a preference could decide only the
    first table of a session where the field decides every one after it.

    **The fourteenth is `measurements`, and it arrived with the same ticket and from two lines
    above `precision` in the same class** (`Analyzer.java:40`). That is the failure mode a
    registry of *cited* keys has, stated plainly: the key PyFiji had made the key it lacked
    look accounted for, because both sit in one static-initialiser block and only one of them
    had a reader. It is `Analyzer.systemMeasurements` -- which numbers `Analyze > Measure`
    takes, whether they are limited to the threshold, whether the row carries a label -- and
    its default of 19 (`AREA+MEAN+MIN_MAX`) is what puts four columns in a fresh install's
    Results table from three bits.

    **The fifteenth is `.group.names`, and it is the first dotted one**
    ([#302](https://github.com/aseeber/PyFiji/issues/302)). `Prefs.set` stores under
    `KEY_PREFIX + key` (`Prefs.java:41,:232`), so ij1's source spells `group.names` and the
    file's line is `.group.names` — the namespace `Key.dotted` reports, and the one every
    dotted key in the registry before it sat in *without* a parser, carrying evidence rather
    than being read. It is also the second key here whose writer is not the quit-time save:
    `Roi.saveGroupNames` writes it the moment a group is renamed, as `Prefs.setGuiScale`
    does for `gui.scale`. Its reader is `Roi.groupNamesString`, `roi.py`'s module-level
    `prefs.get`, and it is absent from the team's own file — so the value in force on this
    desktop is `None` and `Roi.getGroupName` answers `None` for all 255 groups.

    A list rather than a count, deliberately: a build ticket that adds a read key has to name it
    here, which is how the ADR's decision stays a decision rather than a number that drifts.

    **`noise.sd` is a read key and is deliberately not here**
    ([#427](https://github.com/aseeber/PyFiji/issues/427)), for `div-by-zero`'s and
    `.javac.target`'s reason: this tuple is the **startup**-read set, and `Filters.sd` is a
    field initialiser of a plugin class, so ij1 reads it the first time
    `Process ▸ Noise ▸ Add Specified Noise...` is clicked and not at launch.
    `tests/test_filters.py` is where that membership is asserted from the other side, as
    `tests/test_compiler_rows.py` does for `.javac.target`.
    """
    read = {k.name for k in prefs.REGISTRY if k.read_from_file}
    assert read == {"roicolor", "showcolor", "fcolor", "bcolor", "menu.size",
                    "gui.scale", "dir.image",
                    "new.type", "new.fill", "new.width", "new.height", "new.slices",
                    "measurements", "precision", ".group.names"}
    assert {k.name for k in prefs.REGISTRY if k.read_from_file and k.dotted} \
        == {".group.names"}


def test_every_persisted_key_cites_both_ends_and_a_timing():
    for k in prefs.REGISTRY:
        if not k.persisted:
            continue
        assert k.load and k.save
        assert k.timing in (prefs.CLASS_LOAD, prefs.CALL_SITE), k.name


def test_every_session_scoped_key_says_why_it_is_not_persisted():
    """A bare `persisted=False` would be an assertion; the note is the evidence.
    Six of them, each failing the check a different way — and two fail it the most
    completely, with no key, no bit constant and nothing commented out either.
    #57's `OPEN_GRAYSCALE_JPEGS_AS_RGB` was the first; #224 added
    `FULL_RANGE_16BIT_INVERSIONS`, which is the same shape and arrives from a dialog
    rather than only from a macro function.

    **Named rather than counted**, which is the neighbouring test's rule and matters more
    here: `Key` cannot tell the two shapes apart. A field whose load and save are
    *commented out* is a preference somebody switched off, and a field with no pair at all
    was never one — and both spell `load=None, save=None`. Only the note carries the
    difference, so the list is what a ticket adding a sixth has to edit.
    """
    session = [k for k in prefs.REGISTRY if not k.persisted]
    assert {k.name for k in session} == {
        "scale.conversions",
        "prefs.options2 bit CALIBRATE_CONVERSIONS",
        "prefs.fullRange16bitInversions",
        "prefs.autocontrast",
        "prefs.openGrayscaleJpegsAsRGB",
        "16-bit range",
    }
    for k in session:
        assert k.note, f"{k.name} claims to be session-scoped without saying why"
        assert not k.read_from_file


def test_the_dotted_property_reports_the_namespace():
    """`Prefs.set` throws unless the key has a dot at index >= 1 and stores under
    `"." + key`, so a leading dot in the file marks the plugin namespace."""
    assert prefs.Key(".zproject.method", 0).dotted
    assert not prefs.MENU_SIZE.dotted


def test_getInt_is_Integer_decode_and_not_int():
    """Three radix prefixes. The octal branch is the one that bites: `085` is 69."""
    assert prefs.parse_int("85") == 85
    assert prefs.parse_int("0755") == 493
    assert prefs.parse_int("#FFFF00") == 0xFFFF00
    assert prefs.parse_int("0xff") == 255
    assert prefs.parse_int("-12") == -12
    for bad in ("", "12 ", " 12", "#", "zz", "1_0", "1.5", "09"):
        with pytest.raises(ValueError):
            prefs.parse_int(bad)


def test_getColor_treats_0xaaa_as_absent_which_is_a_reachable_colour():
    """`Prefs.java:810-811`. ij1's own defect: a file asking for `#000AAA` gets the
    default instead. ADR 0005 reproduces Fiji's defects rather than improving them."""
    assert prefs.parse_color("#000AAA") is None
    assert prefs.parse_color("#000AAB") == (0, 10, 171)
    assert prefs.parse_color("nonsense") is None      # getInt swallows and defaults


def test_a_colour_the_file_cannot_express_falls_back_to_the_default():
    prefs.load(FIXTURE)
    prefs._file["roicolor"] = "#000AAA"
    assert prefs.get(prefs.ROICOLOR) == (255, 255, 0)


def test_getBoolean_is_equals_true_and_nothing_else():
    """`Prefs.java:805`. `TRUE`, `1` and `yes` are all false, and none is an error."""
    assert prefs.parse_bool("true") is True
    for other in ("TRUE", "True", "1", "yes", "", "false"):
        assert prefs.parse_bool(other) is False


def test_the_properties_reader_handles_what_split_equals_cannot():
    text = ("# a comment\n"
            "! also a comment\n"
            "\n"
            "plain=value\n"
            "colon:value\n"
            "space value\n"
            "esc\\=key=v\n"
            "trailing=two words \n"
            "continued=one \\\n"
            "    two\n"
            "unicode=\\u00e9\n"
            "tabbed=a\\tb\n"
            "newline=a\\nb\n"
            "win=C\\:\\\\dir\\\\f.tif\n")
    got = prefs.parse_properties(text)
    assert got == {"plain": "value", "colon": "value", "space": "value",
                   "esc=key": "v", "trailing": "two words ",
                   "continued": "one two", "unicode": "é",
                   "tabbed": "a\tb", "newline": "a\nb",
                   "win": "C:\\dir\\f.tif"}


def test_convertShortcutToCode_is_transcribed_including_its_zeros():
    """`Menus.java:1553-1594`. A 0 is not an error: `addPluginItem` then leaves the
    bracket in the label, so `Foo[ctrl]` really is a menu row called `Foo[ctrl]`."""
    assert menus.shortcut_code("u") == 85               # VK_U
    assert menus.shortcut_code("J") == 274              # VK_J + 200
    assert menus.shortcut_code("0") == 48               # VK_0
    assert menus.shortcut_code("F1") == 112
    assert menus.shortcut_code("F9") == 120
    assert menus.shortcut_code("F10") == 121
    assert menus.shortcut_code("F12") == 123
    assert menus.shortcut_code("N5") == 101             # VK_NUMPAD5
    assert menus.shortcut_code("N/") == 111             # VK_DIVIDE
    for none in ("F13", "F0", "N?", "ctrl", "", "$", "ab"):
        assert menus.shortcut_code(none) == 0


def test_a_function_key_takes_no_menu_accelerator_and_keeps_its_bracket():
    """`Menus.java:535-541`: the label is only trimmed when the code is not a
    function key, and the code is then reset to 0 so no `MenuShortcut` is made."""
    entry = menus.parse_plugin_entry('h,"Thing[F5]",ij.plugin.Thing')
    assert entry == ("h", "Thing[F5]", "", False, "ij.plugin.Thing")


def test_an_unparseable_bracket_stays_in_the_label():
    entry = menus.parse_plugin_entry('h,"Thing[ctrl]",ij.plugin.Thing')
    assert entry[1] == "Thing[ctrl]"
    assert entry[2] == ""


def test_a_bracket_at_position_zero_is_not_a_shortcut():
    """`openBracket>0`, `Menus.java:531` — a label that is nothing but a bracket
    keeps it."""
    assert menus.parse_plugin_entry('h,"[u]",ij.plugin.Thing')[1] == "[u]"


def test_a_separator_row_records_no_class_name():
    """`addPluginItem` returns before `pluginsTable.put` for a separator
    (`Menus.java:518-522`), so a separator must not register a command. Without the
    class name asserted, the whole early return looks redundant: the fallthrough
    finds the same label.
    """
    assert menus.parse_plugin_entry('h,"-",ij.plugin.Thing') ==         ("h", "-", "", False, "")


def test_an_uppercase_A_is_the_bottom_of_the_shift_encoded_range():
    """265 is `VK_A + 200` (`Menus.java:542`), so `A` is the boundary the range has
    to include — and the team's own `J` is comfortably inside it, which is why only
    this case can catch an off-by-one at the low end."""
    assert menus.shortcut_code("A") == 265
    assert menus.parse_plugin_entry('h,"Thing[A]",ij.plugin.Thing') ==         ("h", "Thing", "A", True, "ij.plugin.Thing")


def test_a_comma_in_the_label_splits_on_the_LAST_comma():
    """`lastIndexOf(',')` (`Menus.java:523`), which is why a label may contain a
    comma and a class name may not. All four of the team's rows have a comma in
    neither, so nothing else can tell the two directions apart."""
    assert menus.parse_plugin_entry('h,"Foo, bar[u]",ij.plugin.Thing') ==         ("h", "Foo, bar", "u", False, "ij.plugin.Thing")


def test_a_gap_in_the_plugin_numbering_truncates_the_list():
    """`Menus.java:604-605` breaks at the first absent index, so a file with
    `plugin00` and `plugin02` loses the second row in Fiji too."""
    prefs.load(FIXTURE)
    del prefs._file["plugin02"]
    assert [e[1] for e in menus.hotkeys()] == ["*Z Project...", "*Tile"]


def test_a_rows_label_carries_no_accelerator_because_ij1_strips_it_first():
    """**`menus.row_command` is gone with the table it undid** (#68).

    It existed to strip this module's own `^^J` notation back off a row, because `MENUS`
    spelled an accelerator into the label. ij1 never does: `addPluginItem` removes the
    bracket at `:529-537` and only then keys `pluginsTable` at `:553`, so by the time a
    row exists its label *is* its command and there is nothing to undo. Asserted on the
    row that used to need it — the team's `plugin01`, `"*Tile[J]"`.
    """
    prefs.load(FIXTURE)
    tile = next(i for i in menus.find_menu("Plugins > Shortcuts").items
                if i.label.startswith("*Tile"))
    assert tile.label == "*Tile"
    assert (tile.shortcut, tile.shift) == (74, True)          # J, uppercase
    assert menus.get_commands()["*Tile"] == 'ij.plugin.Hotkeys("Tile")'


def test_there_is_no_untabled_submenu_left_to_render():
    """`Plugins ▸ Macros` was the example of a submenu no table described, so
    `submenu_items` answered it with one `(contents)` row. It has its seven props rows now
    — `macros01`-`macros07`, declared by `plug-in01=>"Macros"` rather than by a source line
    — and **nothing in the tree is a placeholder**, which is `--check`'s own assertion.

    The empty submenu that remains is a different thing: `File ▸ Open Recent` is created
    and attached with no rows (`addOpenRecentSubMenu` puts `menu.add` outside the loop,
    `Menus.java:414-422`), which is what ij1 shows on a fresh install. Empty because ij1's
    is, not hollow because PyFiji has no table.
    """
    assert len(menus.menu_rows("Plugins > Macros")) == 7
    assert menus.menu_rows("File > Open Recent") == []
    assert not [i for _p, i in menus.menu_bar().leaves() if i.label == "(contents)"]


def test_the_shortcuts_table_keeps_its_load_bearing_trailing_spaces():
    """`Menus.getMenu` matches a label exactly, which is why Fiji has two
    `Plugins ▸ Utilities` menus. `IJ_Props.txt` writes two of these six with a
    trailing space and Fiji's own menu reports them that way."""
    rows = menus.menu_rows("Plugins > Shortcuts")
    assert rows[0] == "Add Shortcut... "
    assert rows[1] == "Add Shortcut by Name... "
    assert rows[2] == "Remove Shortcut..."
    # And the command table is keyed by the untrimmed label, or a click cannot find it.
    assert "Add Shortcut... " in menus.get_commands()
    assert "Add Shortcut..." not in menus.get_commands()


def test_the_inert_bits_are_the_four_that_differ_from_ij1s_default():
    differ = [b for b in prefs.OPTIONS_BITS
              if bool(TEAM_OPTIONS & b.mask) != bool(prefs.OPTIONS_DEFAULT & b.mask)]
    assert {b.name for b in differ} == {b.name for b in prefs.INERT_DIFFERENCES}
    assert not any(b.loaded for b in differ)


def test_defaults_match_what_ij1_serves_with_no_prefs_file():
    assert prefs.get(prefs.ROICOLOR) == (255, 255, 0)
    assert prefs.get(prefs.USE_INVERTING_LUT) is False
    assert prefs.get(prefs.DO_SCALING) is True          # hard-coded true, :15
    assert prefs.get(prefs.AUTO_CONTRAST) is False
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 0    # 0 = autoscaling
    assert prefs.get(prefs.OPTIONS) == prefs.OPTIONS_DEFAULT


def test_a_session_set_is_visible_and_a_reset_undoes_it():
    prefs.set(prefs.DEFAULT_16BIT_RANGE, 12)
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 12
    prefs.reset()
    assert prefs.get(prefs.DEFAULT_16BIT_RANGE) == 0


def test_the_registry_never_writes_ij1s_file(tmp_path):
    """**`IJ_Prefs.txt` is never written**, which is what this test protects now.

    It asserted `not hasattr(prefs, "save")` from
    [#30](https://github.com/aseeber/PyFiji/issues/30) until
    [#649](https://github.com/aseeber/PyFiji/issues/649), and ADR 0011 decision 1 cited it
    by name for that. There is a `save` now — ADR 0022 — and the claim ADR 0011 was always
    making is the one below: not *PyFiji cannot write a preferences file* but *PyFiji
    cannot write **that** preferences file*.

    **The new pin is the stronger of the two**, and that is worth the line rather than an
    apology for the change. `not hasattr(prefs, "save")` would have passed on a tree whose
    writer was called `write_preferences` and overwrote the team's own file on every quit;
    this one fails on any writer that will put bytes in a file called `IJ_Prefs.txt`,
    whatever the function is named and wherever the directory is. An absence is a weak
    proxy for a prohibition and it held for 619 tickets because nothing had tried.

    The name test rather than a path test is `prefs.save`'s own ruling: a path test would
    pass for an `IJ_Prefs.txt` anywhere but `prefs_path`'s three rungs, and it is the file
    Fiji reads wherever a portable install put it.
    """
    with pytest.raises(ValueError, match="which is the file Fiji reads"):
        prefs.save(tmp_path / prefs.PREFS_NAME)
    assert not (tmp_path / prefs.PREFS_NAME).exists(), (
        "the refusal has to come before the open, not after the write")
    # And the three rungs `prefs_path` searches, by name rather than by location: whichever
    # of them a launch resolves to, the file at the end of it is this one.
    assert prefs.PREFS_NAME == "IJ_Prefs.txt"
    assert prefs.pyfiji_prefs_path().name != prefs.PREFS_NAME


def test_the_suite_never_writes_preferences_under_the_real_home(tmp_path_factory):
    """ADR 0022 section 4, asserted from inside the session it protects.

    `tests/conftest._pyfiji_preferences_go_to_a_temporary_directory` sets the redirect once
    per session and cannot check itself; this is the check.

    **The claim is pytest's temporary root and not *"outside the home directory"***, which
    a first draft asserted and which is false on Windows for a reason worth keeping: this
    box's `TEMP` is `C:\\Users\\<user>\\AppData\\Local\\Temp`, so every `tmp_path` in the
    suite *is* under the home. The hazard R3 names is writing into the place a real launch
    writes, not writing into any descendant of `~`, and the two readings only differ on a
    platform where they differ — which is this one.
    """
    here = Path(prefs.pyfiji_prefs_dir()).resolve()
    root = Path(tmp_path_factory.getbasetemp()).resolve()
    assert root == here.parent or root in here.parents, (
        f"{here} is not under pytest's {root}; the session fixture is not in force")
    prefs.set_pyfiji_prefs_dir(None)
    try:
        unredirected = Path(prefs.pyfiji_prefs_dir())
    finally:
        prefs.set_pyfiji_prefs_dir(here)
    assert unredirected != here
    assert unredirected.name == prefs.FIJERA_PREFS_FOLDER_NAME == prefs.PYFIJI_PREFS_FOLDER_NAME == "Fijera"
    assert prefs.pyfiji_prefs_path().name == prefs.FIJERA_PREFS_NAME == prefs.PYFIJI_PREFS_NAME == "Fijera_Prefs.txt"
    # **`reset` does not clear it**, which is the asymmetry the whole guarantee rests on.
    prefs.reset()
    assert Path(prefs.pyfiji_prefs_dir()).resolve() == here


def test_fijera_home_migration_one_way_fallback_and_test_isolation(monkeypatch, tmp_path):
    """ADR 0022 addendum: ~/Fijera/Fijera_Prefs.txt with one-way read-only legacy fallback.

    Exercises the public `prefs` + `crash_log` boundary against an isolated fake `$HOME`:
    1. Fresh home resolves `~/Fijera/Fijera_Prefs.txt` and `~/Fijera/crash.log`.
    2. When `~/Fijera/Fijera_Prefs.txt` does not exist yet, `load` reads legacy
       `~/PyFiji/PyFiji_Prefs.txt` read-only on top of `IJ_Prefs.txt` without touching it,
       and `save` writes exclusively to `~/Fijera/Fijera_Prefs.txt`.
    3. Once `~/Fijera/Fijera_Prefs.txt` exists, legacy `~/PyFiji/PyFiji_Prefs.txt` is ignored.
    4. When `set_pyfiji_prefs_dir(...)` is active, legacy fallback never reads `$HOME`.
    """
    import os

    from pyfiji.ui import crash_log, theme

    fake_home = tmp_path / "fake_home"
    fake_home.mkdir()
    monkeypatch.setattr(
        os.path, "expanduser",
        lambda p: str(fake_home) if p == "~" else p,
    )

    session_dir = prefs.pyfiji_prefs_dir()
    try:
        prefs.set_pyfiji_prefs_dir(None)
        prefs.reset()

        # 1. Fresh home paths
        expected_dir = fake_home / "Fijera"
        expected_file = expected_dir / "Fijera_Prefs.txt"
        assert Path(prefs.pyfiji_prefs_dir()) == expected_dir
        assert prefs.pyfiji_prefs_path() == expected_file
        assert crash_log.default_crash_log_path(env={}) == expected_dir / "crash.log"
        assert theme.saved_theme_mode(load_from_disk=True) is None

        # 2. Legacy-only upgrade: read-only fallback from ~/PyFiji/PyFiji_Prefs.txt
        legacy_dir = fake_home / "PyFiji"
        legacy_dir.mkdir()
        legacy_file = legacy_dir / "PyFiji_Prefs.txt"
        legacy_content = ".fijera.theme=dark\n.legacy.only=from-pyfiji\n"
        legacy_file.write_text(legacy_content, encoding="latin-1")

        # `fijera --info` reads theme via `saved_theme_mode(load_from_disk=True)` before prefs.load()
        assert theme.saved_theme_mode(load_from_disk=True) == "dark"

        prefs.load(FIXTURE)
        assert prefs.pyfiji_loaded_path() == legacy_file
        assert prefs.file_value(".fijera.theme") == "dark"
        assert prefs.file_value(".legacy.only") == "from-pyfiji"
        assert prefs.loaded_path() == FIXTURE

        # Saving migrates into ~/Fijera/Fijera_Prefs.txt without altering legacy ~/PyFiji/
        prefs.set_string("legacy.only", None)
        prefs.set_string("fijera.theme", "light")
        saved = prefs.save(when="Sun Dec 27 00:00:00 GMT 2026")
        assert saved == expected_file
        assert expected_file.is_file()
        assert legacy_file.read_text(encoding="latin-1") == legacy_content

        # 3. Post-migration: ~/Fijera/Fijera_Prefs.txt wins and legacy file is ignored
        prefs.reset()
        assert theme.saved_theme_mode(load_from_disk=True) == "light"
        prefs.load(FIXTURE)
        assert prefs.pyfiji_loaded_path() == expected_file
        assert prefs.file_value(".fijera.theme") == "light"
        assert prefs.file_value(".legacy.only") is None

        # 4. Test override isolation: empty override dir never falls back to fake_home/PyFiji
        isolated_dir = tmp_path / "isolated_override"
        isolated_dir.mkdir()
        prefs.set_pyfiji_prefs_dir(isolated_dir)
        prefs.reset()
        assert theme.saved_theme_mode(load_from_disk=True) is None
        prefs.load(FIXTURE)
        assert prefs.pyfiji_loaded_path() is None
        assert prefs.file_value(".legacy.only") is None
    finally:
        prefs.set_pyfiji_prefs_dir(session_dir)
        prefs.reset()


# ---------------------------------------------------------------------------
# The write half — ADR 0022
# ---------------------------------------------------------------------------

def test_set_string_is_prefs_sets_three_arms_and_its_refusal():
    """`Prefs.set(String,String)`, `Prefs.java:225-232`.

    The guard is `indexOf('.')<1` and **not** `<0`, so a key already beginning with a dot
    is refused too — `ijPrefs` would end up holding `..foo`. `None` is Java's `null` and
    removes, which is the arm `Prefs.saveLocation` and `ImageJ.run:863` reach.
    """
    prefs.reset()
    prefs.set_string("binary.count", "7")
    assert prefs.file_value(".binary.count") == "7"
    prefs.set_string("binary.count", None)
    assert prefs.file_value(".binary.count") is None
    prefs.set_string("binary.count", None)          # removing twice is ij1's no-op
    for refused in ("nodot", ".leading", ""):
        with pytest.raises(ValueError, match="Key must have a prefix"):
            prefs.set_string(refused, "x")


def test_save_convert_is_properties_own_escaper_and_the_key_value_asymmetry_is_the_point():
    """`java.util.Properties.saveConvert`, the private helper `store0` calls.

    **The asymmetry is the whole of it**: a key escapes every space and a value escapes
    only a leading one, because `Properties.load` ends a key at the first unescaped space
    and ends a value nowhere. `escapeUnicode` is always true on `store(OutputStream,…)`'s
    path, so the output is pure ASCII and `latin-1` can never meet a byte it did not write.

    Graded by round trip through `parse_properties`, which is the inverse and was here
    first — so this is the two halves of `Properties` agreeing rather than one of them
    being asserted against a literal.
    """
    assert prefs.save_convert("a b", True) == "a\\ b"
    assert prefs.save_convert("a b", False) == "a b"
    assert prefs.save_convert(" lead", False) == "\\ lead"
    assert prefs.save_convert("x=y:z#w!v", False) == "x\\=y\\:z\\#w\\!v"
    assert prefs.save_convert("C:\\dir\\", False) == "C\\:\\\\dir\\\\"
    assert prefs.save_convert("a\tb\nc", False) == "a\\tb\\nc"
    assert prefs.save_convert("\u00e9", False) == "\\u00e9"
    for raw in ("a b", " lead", "x=y:z#w!v", "C:\\dir\\", "a\tb", "\u00e9", "#hash"):
        text = prefs.save_convert("k", True) + "=" + prefs.save_convert(raw, False)
        assert prefs.parse_properties(text) == {"k": raw}, raw


def test_the_written_file_is_the_fixtures_own_bytes_for_the_keys_it_carries():
    """`store_properties` against `docs/wayfinder/ij-prefs-fixture.txt`, which is the real
    file's escaping and not this port's idea of it.

    **The strongest check available without a JVM**: the fixture's lines were written by
    `java.util.Properties.store` on the team's machine, so re-emitting the same key and
    value has to give the same bytes. `dir.image` is the one that matters — it is the only
    value in the file carrying a colon *and* backslashes *and* a trailing separator, which
    is three of `saveConvert`'s branches in one string.
    """
    prefs.reset()
    prefs.load(FIXTURE)
    raw = {}
    for line in FIXTURE.read_text(encoding="latin-1").splitlines():
        if line.startswith("#"):
            continue
        raw[line] = True
    table = {k: prefs.file_value(k) for k in prefs.file_keys()}
    written = prefs.store_properties(table, "c", "w").splitlines()[2:]
    missing = [line for line in written if line not in raw]
    assert missing == [], missing
    assert "dir.image=C\\:\\\\fixture\\\\dir\\\\" in written


def test_a_save_round_trips_every_dotted_key_and_the_registry_keys_with_a_saver(tmp_path):
    """`Prefs.savePreferences` into PyFiji's file, then `load` reading it back.

    Three claims, and the third is the one ADR 0022 section 2 is for:

    * `savePluginPrefs`' round trip — every dotted key comes back, loaded plugin or not.
    * The built delegates put their keys in; `SAVE_GAPS`' do not.
    * **PyFiji's file wins the layering.** Written with `@Main` changed and then loaded
      over the unmodified fixture, the changed value is what `get` sees.
    """
    prefs.reset()
    prefs.load(FIXTURE)
    dotted = {k for k in prefs.file_keys() if k.startswith(prefs.KEY_PREFIX)}
    prefs.set_string("Control_Panel.@Main", "51 22 136 426")
    written = prefs.save(tmp_path / prefs.PYFIJI_PREFS_NAME, when="w")
    back = prefs.parse_properties(written.read_text(encoding="latin-1"))

    assert dotted <= set(back), sorted(dotted - set(back))
    assert back[".Control_Panel.@Main"] == "51 22 136 426"
    for built in ("jpeg", "fps", "div-by-zero", "noise.sd", "dir.image",
                  "measurements", "precision", "new.type", "ap.options"):
        assert built in back, built
    for gap in prefs.SAVE_GAPS:
        assert gap not in back, f"{gap} is in SAVE_GAPS and in the file"

    # The layering: ij1's file first, PyFiji's over it.
    #
    # **The redirect is saved and restored by hand here**, because `prefs.reset` leaves it
    # alone on purpose (ADR 0022 section 4) and so no fixture in this file can undo it. A
    # first draft of this test left `tmp_path` in force and four tests in two other files
    # went red in combination and passed alone — a leaked module-level slot deciding another
    # test's outcome, which is the shape `open_dialog.reset`'s own docstring exists for.
    session_dir = prefs.pyfiji_prefs_dir()
    try:
        prefs.reset()
        prefs.set_pyfiji_prefs_dir(tmp_path)
        prefs.load(FIXTURE)
        assert prefs.file_value(".Control_Panel.@Main") == "51 22 136 426"
        assert prefs.pyfiji_loaded_path() == written
        assert prefs.loaded_path() == FIXTURE
        # And a key PyFiji's file does not hold still comes from ij1's, which is the clause
        # that makes a lossy save affordable.
        assert prefs.file_value(".bioformats.stackOrder") == "XYCZT"
        assert prefs.get(prefs.MENU_SIZE) == 15, "an undotted key no delegate re-puts"
    finally:
        prefs.set_pyfiji_prefs_dir(session_dir)
        prefs.reset()


def test_save_gaps_accounts_for_every_key_ij1s_own_method_writes_that_this_one_does_not():
    """ADR 0022 section 3's partition, from both ends.

    `prefs.SAVE_GAPS` is prose, so what a test can grade is that **no entry is stale**: a
    key named there must not appear in a written file, and a key a delegate writes must not
    be named there. The first direction is asserted in the test above over a real save; this
    one is the second, plus the shape of the sentences — every entry cites the ij1 line it
    declines, which is what keeps it a transcription note rather than a to-do list.
    """
    for key, why in prefs.SAVE_GAPS.items():
        assert "(:" in why and ")" in why, (key, why)
        assert "--" not in why, (key, "an em dash, not two hyphens")
    # The four colours are one statement group in ij1 and four entries here, because the
    # file carries four keys: a gap is keyed by what is missing from the *file*.
    assert {"roicolor", "showcolor", "fcolor", "bcolor"} <= set(prefs.SAVE_GAPS)
    # And `prefs.options` is named with its sibling word, because `saveOptions` writes both
    # and naming one would leave a reader hunting for the other.
    assert {"prefs.options", "prefs.options2"} <= set(prefs.SAVE_GAPS)


def test_the_legal_16bit_ranges_are_ij1s():
    """ImagePlus.setDefault16bitRange, :3193-3197 — anything else falls back to
    0 rather than raising, so 11 is not a range."""
    from pyfiji.ij1.image_plus import LEGAL_16BIT_RANGES
    assert LEGAL_16BIT_RANGES == (0, 8, 10, 12, 14, 15, 16)
    assert 11 not in LEGAL_16BIT_RANGES


# ===========================================================================
# Tier 3 — arithmetic
# ===========================================================================

def test_the_teams_options_word_is_ij1s_default_put_through_one_save():
    """The ticket's finding as one identity. Clear the two bits `saveOptions` has no
    term for, set the two it writes from a field `loadOptions` never fills, and
    ij1's default becomes the team's value exactly — so `prefs.options=549601296`
    is not configuration, it is a fixed point of ij1's own save.
    """
    word = prefs.OPTIONS_DEFAULT
    word &= ~prefs.ANTIALIASING_BIT.mask        # forced false at Prefs.java:557
    word &= ~prefs.ANTIALIASED_TOOLS_BIT.mask   # no term in saveOptions at all
    word |= prefs.DOUBLE_BUFFER_BIT.mask        # saved from a field, never loaded
    word |= prefs.SHOW_ALL_SLICE_ONLY_BIT.mask  # load commented out at :570
    assert word == TEAM_OPTIONS


def test_ij1s_default_options_word_is_the_sum_of_its_six_named_bits():
    """`Prefs.java:552-553` on the non-Mac branch."""
    assert prefs.OPTIONS_DEFAULT == 549457938
    assert prefs.OPTIONS2_DEFAULT == 2


def test_the_masks_are_the_bit_positions():
    for b in prefs.OPTIONS_BITS:
        assert b.mask == 1 << b.position
        assert 0 <= b.position <= 30


# ===========================================================================
# Where am I installed — one answer, two callers
#
# `Prefs.getImageJDir` and the `"imagej"` arm of `IJ.getDirectory`, which
# `File ▸ Open Samples` needs because every sample is cached under
# `<imagej dir>/samples`. Spans two of the four tiers above, so each test says
# which one it is rather than the section claiming one.
# ===========================================================================

def test_the_effect_reference_measured_this_very_function():
    """TIER 0. `<fiji>` in the reference is not a stand-in for the install root —
    it is `IJ.getDirectory("imagej")`'s own return value, measured.

    `tools/command_effects.js:349` builds the redaction token as
    `String(IJ.getDirectory("imagej")).replace(/\\\\/g,"/").replace(/\\/$/,"")`, so
    every `img.fi=<fiji>/samples/…` cell is this function's answer on the team's
    running Fiji with one trailing separator stripped. That strip is the evidence
    for the convention asserted below: it is there because the separator was.
    """
    effects = (DOCS / "command-effects.tsv").read_text(encoding="utf-8")
    rows = [line.split("\t") for line in effects.split("\n")[1:] if line]
    samples = [r for r in rows if r[1].startswith("File > Open Samples >")
               and "img.fi=<fiji>" in r[9]]
    assert len(samples) == 36
    for row in samples:
        assert "img.fi=<fiji>/samples/" in row[9], row[0]


def test_the_answer_is_the_working_directory_with_one_separator():
    """TIER 2. `Prefs.java:389` is `ijPath + File.separator` over a rung holding
    `user.dir`, so the whole function is the working directory plus a separator."""
    import os

    assert prefs.imagej_dir() == os.getcwd() + os.sep


def test_the_drive_root_doubling_is_reproduced_not_smoothed_over(monkeypatch):
    """TIER 2. `:389` is a bare `+`, and at a drive root `user.dir` already ends in
    a separator — so ij1 answers `C:\\\\`. ADR 0005 reproduces Fiji's defects, and
    asserting the doubling *away* would have been the improvement it forbids.
    `command_effects.js:386`'s `FIJI_DIR.length > 3` guard is ij1-side corroboration
    that the case is real.
    """
    import os

    root = "C:" + os.sep
    prefs.reset()                                # a launch, so the capture is fresh
    monkeypatch.setattr(os, "getcwd", lambda: root)
    assert prefs.imagej_dir() == root + os.sep
    # ...and `prefs_path`'s `[:-1]` takes it back off, which is why the doubling
    # never reaches a path that gets opened.
    assert prefs.imagej_dir()[:-1] == root


def test_a_caller_concatenating_samples_lands_on_the_right_thing():
    """TIER 2, and the ticket's third criterion — whose subject is
    `IJ.getDirectory`, so it is asserted through the facade and not only on
    `Prefs.getImageJDir`.

    The convention the trailing separator exists for, and the reason
    `Prefs.getHomeDir`'s javadoc (`:374-375`) names it as the difference between the
    two methods. `Open Samples` reaches the cache by concatenation, so a missing
    separator glues the directory to the folder name and an extra one doubles it.
    """
    import os

    from pyfiji.ij1 import ij
    assert ij.get_directory("imagej") + "samples" == os.path.join(os.getcwd(),
                                                                 "samples")


def test_the_answer_is_frozen_within_one_run_as_ij1s_is(tmp_path, monkeypatch):
    """TIER 2, and **the assertion that stops a live `os.getcwd()` creeping back
    in.** ij1 cannot move this answer mid-session twice over: Java has no `chdir`,
    so `user.dir` is fixed at JVM start, and `Prefs.java:304`'s
    `if (ImageJDir==null)` then freezes it again. `ImageJDir` is assigned at exactly
    two lines in `Prefs.java` — the guarded `:305` and `setHomeDir`'s `:447`.

    So a directory change *within* one run must not relocate the sample cache. A
    `return os.getcwd() + sep` passes every other test in this section and fails
    this one.
    """
    before = prefs.imagej_dir()
    monkeypatch.chdir(tmp_path)
    assert prefs.imagej_dir() == before


def test_two_launches_from_two_directories_give_two_answers(tmp_path, monkeypatch):
    """TIER 2, and the consequence `imagej_dir`'s docstring states out loud — for
    *launches*, which is what the ticket asked for and what ij1 actually does.

    `reset` is what makes this a second launch rather than a directory change:
    ij1 captures `user.dir` once per JVM, so clearing the capture is the only
    honest model of starting again somewhere else.
    """
    import os

    first = prefs.imagej_dir()
    monkeypatch.chdir(tmp_path)
    prefs.reset()                                             # the second launch
    second = prefs.imagej_dir()
    assert second != first
    assert second == str(tmp_path) + os.sep


def test_the_facade_really_delegates_rather_than_recomputing(monkeypatch):
    """TIER 2. `IJ.java:1884-1885` is `dir = Prefs.getImageJDir()`, so the facade
    must *ask* rather than reach for the working directory itself — otherwise the
    ticket's one-notion goal is two notions that happen to agree.

    Moving the shared function's answer is the only assertion that can tell those
    apart; equality against `prefs.imagej_dir()` cannot, since a duplicated
    implementation satisfies it. Title matching is `toLowerCase(Locale.US)`
    (`:1867`), so the case a caller types does not matter.
    """
    from pyfiji.ij1 import ij
    monkeypatch.setattr(prefs, "imagej_dir", lambda: "Q:" + ij.FILE_SEPARATOR)
    for spelling in ("imagej", "ImageJ", "IMAGEJ"):
        assert ij.get_directory(spelling) == "Q:" + ij.FILE_SEPARATOR


def test_every_other_arm_of_getDirectory_refuses_by_name():
    """TIER 2. Ten of ij1's fourteen named titles reach `OpenDialog` or a system
    property PyFiji has no equivalent of, and an unrecognised title reaches a
    `DirectoryChooser`. A `None` return would be ij1's own answer for a
    directory it cannot find, which is exactly why it must not be PyFiji's answer
    for a branch it has not built.

    **The list shed a title three times and then emptied**, which is the point of writing
    the reason down beside each arm rather than only the fact of the refusal:

    * **#75 took `"plugins"` and `"macros"`.** They read `Menus.getPlugInsPath` and
      `Menus.getMacrosPath`, and that state now exists — so their stated reason, *"a
      plugin scan PyFiji does not run"*, went false. They are the first arms here that
      legitimately answer `None`, and `test_ij_path.py` asserts them.
    * **#70 took `"luts"`.** Its reason was *"one line away, deliberately not taken"*,
      which #46 and #75 both honoured. It is still one line; what changed is that
      `Menus.addLuts` is its only ij1 caller and #70 is the ticket that writes that body,
      so the arm now has an owner instead of being a free win. `test_menus.py` asserts it.
    * **[#500](https://github.com/aseeber/PyFiji/issues/500) took the other ten**, as the
      mechanism ticket for them, and two of the ten had stated reasons that were false by
      the time it read them — `"downloads"`'s *"user.home plus ij1's own folder name"*
      (the folder name is the operating system's) and `"cwd"`'s *"would bake PyFiji's
      accident in as ij1's rule"* (`system_properties` gives it ij1's own expression).

    So this test is now the **inverse** of what it was: every named title answers, and the
    one thing that refuses is a title outside the table, which is a `DirectoryChooser` and
    not an arm. An arm leaving this list cost an edit here every time, which is the whole
    reason the reason was stated: a refusal nobody can date is one nobody can retire.
    """
    from pyfiji.ij1 import ij
    from pyfiji.ij1.shortfall import NotTranscribed
    answered = {}
    for title in ij.NAMED_DIRECTORY_TITLES:
        answered[title] = ij.get_directory(title)      # no raise, on any of the fourteen
    #: `plugins` and `macros` answer `None` on a launch with no plugins tree, and `image`
    #: answers `None` with no image in front. Those are ij1's own nulls and not refusals,
    #: which is the distinction `get_directory`'s docstring reserves `None` for.
    assert set(answered) == set(ij.NAMED_DIRECTORY_TITLES) and len(answered) == 14
    assert answered["startup"] == answered["imagej"], (
        "the one pair ij1 writes as two identical statements, :1882-1885")
    #: and the else arm, which is the `DirectoryChooser` and is named as a class.
    with pytest.raises(NotTranscribed) as e:
        ij.get_directory("Choose a folder")
    assert "DirectoryChooser" in str(e.value)
    assert "Choose a folder" in str(e.value)


def test_the_preferences_reader_asks_the_shared_function(tmp_path, monkeypatch):
    """TIER 2, and the drift guard the ticket asks for.

    `getPrefsDir`'s middle rung (`Prefs.java:420-429`) is reachable only when the
    ImageJ directory differs from `user.dir`, which in ij1 means `-ijpath` was
    passed. Driven here by moving the shared function's answer, so that a reader who
    deleted the rung again would fail here.

    **PyFiji has `--ijpath` as of #75**, and the rung is now reachable the way ij1
    reaches it too — `tests/test_ij_path.py`'s
    `test_what_the_ordering_actually_buys_is_where_the_prefs_file_is_found` drives it
    through the flag rather than through a stub, which is the stronger claim. This test
    keeps the stub because its own subject is different: that `prefs_path` *asks*
    `imagej_dir` rather than reaching for the working directory itself.
    """
    from pyfiji.ij1 import ij
    monkeypatch.chdir(tmp_path)                      # no IJ_Prefs.txt in the cwd
    # Stubbed even though the middle rung answers before the home rung is reached:
    # this module's rule is that the suite never reads the developer's own file, and
    # a *broken* middle rung would otherwise fall through to it.
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path / "nohome"))
    elsewhere = tmp_path / "installed"
    elsewhere.mkdir()
    (elsewhere / "IJ_Prefs.txt").write_text("menu.size=15\n", encoding="latin-1")
    monkeypatch.setattr(prefs, "imagej_dir",
                        lambda: str(elsewhere) + ij.FILE_SEPARATOR)
    assert prefs.prefs_path() == elsewhere / "IJ_Prefs.txt"


def test_that_rung_is_inert_today_and_the_transcription_says_so(tmp_path,
                                                               monkeypatch):
    """TIER 2. With nothing moved, the middle rung tests the *same file* the first
    rung already tested — `user.dir` on both sides — so deriving it changes no
    answer. Asserted rather than left implicit, because "the rung is now wired"
    could otherwise be read as "the rung now does something."
    """
    import os

    # The chdir comes before anything asks, so the capture takes `tmp_path` — this
    # models a launch from there rather than a move after one, which is the only
    # arrangement in which the claim below is true.
    monkeypatch.chdir(tmp_path)
    # The home rung is pointed at an empty directory rather than left alone: this
    # module's own rule is that the suite never reads the developer's file, and
    # `~/.imagej/IJ_Prefs.txt` exists on any machine with Fiji installed.
    monkeypatch.setattr(Path, "home", staticmethod(lambda: tmp_path / "home"))
    assert prefs.prefs_path() is None                # no rung finds a file
    (tmp_path / "IJ_Prefs.txt").write_text("menu.size=15\n", encoding="latin-1")
    assert prefs.prefs_path() == tmp_path / "IJ_Prefs.txt"
    # ...and it is the first rung that answered, not the second: the second's
    # directory is the first's.
    assert prefs.imagej_dir() == str(tmp_path) + os.sep


def test_the_home_rung_still_ends_the_search(tmp_path, monkeypatch):
    """TIER 2. `Prefs.java:430-438` — unchanged by this ticket, and asserted so
    that adding the middle rung cannot have shadowed it."""
    from pyfiji.ij1 import ij
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(prefs, "imagej_dir",
                        lambda: str(tmp_path / "nowhere") + ij.FILE_SEPARATOR)
    fake_home = tmp_path / "home"
    (fake_home / ".imagej").mkdir(parents=True)
    (fake_home / ".imagej" / "IJ_Prefs.txt").write_text("", encoding="latin-1")
    monkeypatch.setattr(Path, "home", staticmethod(lambda: fake_home))
    assert prefs.prefs_path() == fake_home / ".imagej" / "IJ_Prefs.txt"


# ===========================================================================
# The reads happen where ij1's do — at class load for a static, in the UI for a row
# ===========================================================================

def test_the_toolbar_constants_are_read_at_import_not_assumed():
    """`Toolbar.foregroundColor` and `Prefs.multiPointMode` are statics, so ij1 fixes
    them at class load and PyFiji fixes them at import. Their *values* on this
    machine are ij1's defaults, so only a reload against a different file can tell a
    read from a hardcoded constant.
    """
    import importlib

    # `prefs.load` FIRST, and the import after it — importing `toolbar` reads four
    # keys, so the other order raises `PrefsLoadedTooLate`. That is the guard
    # working, and this test tripped it while being written.
    prefs.load(FIXTURE)
    toolbar = importlib.import_module("pyfiji.ij1.toolbar")
    prefs._file["fcolor"] = "#123456"
    prefs._file["prefs.options"] = str(prefs.OPTIONS_DEFAULT
                                       & ~prefs.MULTI_POINT_MODE_BIT.mask)
    try:
        importlib.reload(toolbar)
        assert toolbar.FOREGROUND_COLOR == (0x12, 0x34, 0x56)
        assert toolbar.MULTI_POINT_MODE is False
    finally:
        prefs.reset()
        importlib.reload(toolbar)
    assert toolbar.FOREGROUND_COLOR == (255, 255, 255)
    assert toolbar.MULTI_POINT_MODE is True


def test_the_hotkey_rows_render_with_their_accelerators(app):
    """The submenu branch of `_build_menus` had no accelerator handling until #30,
    so this is the assertion that `_add_row` is shared rather than duplicated: a
    submenu that ignored the suffix would show `*Tile ^^J` as literal text.
    """
    from pyfiji.ui.main_window import MainWindow
    prefs.load(FIXTURE)
    win = MainWindow()
    rows = None
    for top in win.menubar.actions():
        if top.text() != "Plugins":
            continue
        for item in top.menu().actions():
            if item.text() == "Shortcuts":
                rows = item.menu().actions()
    assert rows is not None, "Plugins > Shortcuts is not in the menu bar"
    # Nine, not ten: the fourth prefs row names a Fiji class and needs the `plugins/`
    # listing to be confirmed — see
    # `test_the_shortcuts_submenu_matches_fijis_ten_rows_less_the_one_an_install_supplies`.
    assert len(rows) == 9
    assert rows[5].isSeparator()
    assert rows[6].text() == "*Z Project...\tCtrl+U"
    assert rows[7].text() == "*Tile\tCtrl+Shift+J"
    assert rows[7].shortcut().toString() == "Ctrl+Shift+J"
    assert rows[8].shortcut().toString() == "Ctrl+0"
