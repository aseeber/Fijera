"""Fiji's two injected status widgets, and the status line (#15, ADR 0013).

Six tiers that fail differently:

0. **The measured reference** — the dumps `tools/searchbar.js`, `tools/taskmonitor.js`
   and `tools/startup_line.js` took off the running Fiji, committed under
   `docs/wayfinder/`, so every claim below re-checks with no Fiji installed.
1. **CommandFinder's constants** — the table width, the row count, the four columns
   and their widths, read at v1.54p.
2. **The match rule**, which is an AND across words and an OR across two fields, and
   is the one part of a search that is a decision rather than plumbing.
3. **The status line**, including ij1's `freeMemory` defect at the K/MB boundary.
4. **The field's mechanism**, which is a prompt held as text rather than as a Qt
   placeholder.
5. **The monitor's inertness, with a control** — the assertion that would otherwise
   prove nothing. Fiji's monitor holding 0 while nothing runs is not evidence; the
   Fiji measurement earned its conclusion by watching ij1's own bar move at the same
   time, and so does the test here.
"""
import io
import re
from pathlib import Path

import pytest

from pyfiji import fiji_status_bar as fsb
from pyfiji.ij1 import command_finder as cf
from pyfiji.ij1 import executer, imagej
from pyfiji.ij1.ij import IJ, free_memory
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager

REFERENCE = Path(__file__).resolve().parents[1] / "docs" / "wayfinder"


def _reference(name):
    """A committed Fiji dump as {first column: rest of the row}.

    Nashorn wrote these, so a Java `double` in one is formatted as a JavaScript
    number — the trap `tests/test_readers.py._js` exists for. Nothing read here is
    numeric except integers, so it does not bite, and the reason it does not is
    worth stating rather than rediscovering.
    """
    rows = {}
    with io.open(REFERENCE / name, encoding="utf-8") as handle:
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if parts and parts[0]:
                rows.setdefault(parts[0], []).append(parts[1:])
    return rows


# -- tier 0: the reference is present and says what this file thinks it says ----
def test_the_committed_reference_holds_fijis_own_widgets():
    ref = _reference("search-reference.tsv")
    assert ref["field.class"][0][0] == (
        "net.imagej.legacy.search.SearchBarHacker$1LegacySearchBar")
    # The superclass chain is the whole scope argument in one line: the widget is
    # Fiji's, and everything it inherits its behaviour from is SciJava's.
    supers = [row[0] for row in ref["field.super"]]
    assert "org.scijava.ui.swing.search.SwingSearchBar" in supers
    assert "javax.swing.JTextField" in supers


def test_fijis_result_surface_is_a_dialog_and_not_a_popup():
    """The ticket called it a popup. It is an 816x339 JDialog titled Quick Search.

    Pinned because ADR 0013's whole boundary rests on it: a popup would have been a
    plausible thing to reproduce, and an 816x339 split pane with a details inspector
    is not.
    """
    ref = _reference("search-reference.tsv")
    new_windows = [row for row in ref["window.after"] if row[-1] == "new=true"]
    assert len(new_windows) == 1
    assert new_windows[0][0].startswith("javax.swing.JDialog@")
    assert new_windows[0][0].endswith("816x339")
    titles = [row for row in ref["popup"]
              if len(row) > 5 and "text=Quick Search" in row[5]]
    assert titles, "the dialog's own title bar text should be in the dump"


def test_an_ij1_command_does_not_register_on_fijis_task_monitor():
    """Tier 0's most load-bearing row, and the reason the monitor stays inert.

    Over 6.1 s of `Gaussian Blur... sigma=8 stack` on a 120-slice stack, ij1's own
    bar moved and the monitor did not. **Both halves are asserted**: without the
    control this is a widget that was idle because nothing was running.
    """
    rows = _reference("task-monitor-reference.tsv")
    samples = [row for key, values in rows.items() if key.isdigit()
               for row in values]
    assert len(samples) > 20, "not enough samples to say anything"
    # Column order: ij1.showBar, ij1.slowX, ij1.fastX, task.value, ...
    assert {row[0] for row in samples} == {"true", "false"}      # the control moved
    assert max(float(row[1]) for row in samples) > 0.9           # ...all the way
    assert {row[3] for row in samples} == {"0"}                  # the monitor did not
    assert {row[4] for row in samples} == {"false"}              # nor indeterminate
    assert {row[6] for row in samples} == {"0"}                  # nor the task list


def test_fijis_startup_line_was_called_not_reconstructed():
    """`ImageJ.version()` by reflection, and it disagrees with both reassemblies.

    The doc used to reconstruct this from `getCommands().size()` and
    `IJ.getVersion()`. Both were wrong — 913 for 843, and no `(Fiji Is Just) `
    prefix — which is why the reflected call is the reference and the reassembly is
    kept beside it as a negative.
    """
    ref = _reference("startup-line-reference.tsv")
    line = ref["startup.line"][0][0]
    assert line == ("(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; "
                    "843 commands; 17 macros")
    assert ref["version() == reassembled?"][0][0] == "false"
    assert ref["Menus.nPlugins"][0][0] == "843"
    assert ref["Menus.getCommands().size()"][0][0] == "913"


# -- tier 1: CommandFinder's constants -----------------------------------------
def test_the_finders_table_geometry_is_ij1s():
    assert cf.TABLE_WIDTH == 640                    # CommandFinder.java:44
    assert cf.TABLE_ROWS == 18                      # :45
    assert cf.COLUMNS == ("Command", "Menu Path", "Class", "File")   # :677-686
    assert cf.COLUMN_WIDTHS == (170, 150, 170, 30)  # :709-712
    assert len(cf.COLUMN_WIDTHS) == len(cf.COLUMNS)


def test_the_menu_path_separator_has_no_spaces_and_omits_the_item():
    """`parseMenu(path + ">" + label, subMenu)`, CommandFinder.java:394.

    The path names the containing menus only — `8-bit`'s is `Image>Type`, not
    `Image>Type>8-bit` — because `parseMenu` extends the path when it *recurses*
    into a submenu and stores the unextended path against the leaf.
    """
    assert cf.PATH_SEPARATOR == ">"
    actions = cf.command_actions()
    assert actions["8-bit"].menu_location == "Image>Type"
    assert actions["Undo"].menu_location == "Edit"       # Menus.java:140


def test_the_path_index_joins_every_submenu_and_not_only_type():
    """`menu_paths` is asserted directly, because the commands cannot reach it all.

    All nine `Image ▸ Type` rows come from `menus.TYPE_ITEMS` and `Undo` is
    top-level, so the `SUBMENU_ITEMS` branch of the walk is unobservable through
    `command_actions` — a mutation that dropped the parent from *that* branch
    survived. It stops being unobservable the day a command lands in a submenu, so
    the branch is asserted through the function's own contract rather than deleted.
    """
    paths = cf.menu_paths()
    assert paths["Undo"] == "Edit"
    assert paths["8-bit"] == "Image>Type"
    # A row one level down that is not in `Image ▸ Type` — the recursion, not a special
    # case for the nine checkboxes.
    submenu_rows = {label: path for label, path in paths.items()
                    if path.count(cf.PATH_SEPARATOR) == 1
                    and not path.startswith("Image>Type")}
    assert submenu_rows, "the recursion into submenus produced nothing"
    tops = {m.label for m in _menu_names().menus}
    for label, path in submenu_rows.items():
        parent, child = path.split(cf.PATH_SEPARATOR)
        assert parent and child, (label, path)
        assert parent in tops
    # And three levels deep, which the old table could not reach: `Menus.java:178` hangs
    # `Animation ` off `Image ▸ Stacks`, so its rows carry a two-separator path.
    assert paths["Stop Animation"] == "Image>Stacks>Animation "


# -- tier 2: the match rule ----------------------------------------------------
@pytest.mark.parametrize("query, expected", [
    ("undo", ["Undo"]),
    ("UNDO", ["Undo"]),                       # `toLowerCase` on both sides
    ("type 8", ["8-bit", "8-bit Color"]),     # one word hits the path, one the name
    ("8 type", ["8-bit", "8-bit Color"]),     # AND, so order cannot matter
    # Four since #47 put `File ▸ Open Samples` on screen, and the two new ones are
    # the rule working rather than leaking: `allWordsMatch` is a case-folded
    # substring test over the whole name, so `Cardio (RGB DICOM)` matches on `RGB`
    # and `HeLa Cells (48-bit RGB)` on the same. ij1 answers this query with the
    # same four.
    # **Six since #68 put the whole tree on screen**, and the two new ones are the rule
    # working rather than leaking: `3-3-2 RGB` is `lookup05` and `Stack to RGB` is
    # `color12`, both props rows that refuse by naming their ij1 class. ij1 answers this
    # query with the same six plus whatever its install adds.
    ("rgb", ["3-3-2 RGB", "Cardio (RGB DICOM)", "HeLa Cells (48-bit RGB)", "RGB Color",
             "RGB Stack", "Stack to RGB"]),
    # Was 0 of 10 and is 2 of 422: `filters09` and `filters10`. A query that found nothing
    # in a hand-written table finds ij1's own rows now, which is the port in one line.
    ("gaussian", ["Gaussian Blur 3D...", "Gaussian Blur..."]),
])
def test_every_word_must_match_the_name_or_the_path(query, expected):
    """CommandFinder.java:104-117 — `allWordsMatch`, over two haystacks.

    The rule is an AND across the query's words and an OR across the command name
    and its menu path. A plain `query in name` test passes `undo` and `rgb` and
    fails `type 8`, which is why the multi-word cases are here.
    """
    assert [row[0] for row in cf.populate_list(query)] == expected


def test_an_empty_query_matches_every_row():
    """Java's `"".split("\\s+")` gives `[""]` and `"".contains("")` is true, so ij1
    shows everything; Python's `"".split()` gives `[]` and `all([])` is true, so this
    does too. Same answer, different route — worth a test because the two languages
    disagree about the intermediate value."""
    assert len(cf.populate_list("")) == len(executer.COMMANDS)
    assert len(cf.populate_list("   ")) == len(executer.COMMANDS)


def test_rows_are_sorted_and_every_one_is_a_real_command():
    rows = cf.populate_list("")
    labels = [row[0] for row in rows]
    assert labels == sorted(labels)                  # :471-472, Arrays.sort
    assert set(labels) == set(executer.COMMANDS)
    # Ten until #38, then 41 (#39), 42 (#40), 53 (#41), 90 (#47) and 91 (#61) — one
    # submenu at a time, each ticket registering the rows whose class `IJ_Props.txt` named.
    #
    # **422 as of #68, and the jump is a change of mechanism rather than of scope.** The
    # refusal loop used to walk four named submenus through `menus.props_commands`; it
    # walks `Menus.getCommands()` now, so every row in the tree that ij1 names a class for
    # refuses by that name and the "labelled, enabled and silent" failure is closed by
    # construction. 416 come off the built command table, plus the six
    # `executer.FIJI_SAMPLE_ROWS` measured off Fiji's own.
    #
    # The literal is here rather than `len(executer.COMMANDS)` on purpose; see
    # `test_the_command_count_comes_from_the_registry_and_not_a_constant`.
    assert len(labels) == 422
    # The finder searches the *registry*, so Fiji's forty-one injected import rows are
    # absent from it while being on screen — the inverse of #40's gap, where the row
    # was findable and unclickable. Both are facts about where a row comes from.
    assert "Image Sequence..." in labels
    assert "Bio-Formats" not in labels


def test_the_class_column_names_pyfijis_own_code():
    """ij1 prints its command table's value here (`ij.plugin.Converter("8-bit")`).

    PyFiji prints its own class, because the column answers "what runs" and printing
    ij1's would be a claim about ij1 rather than an answer about this row.
    """
    actions = cf.command_actions()
    assert (actions["8-bit"].class_command
            == 'pyfiji.ij1.converter.Converter("8-bit")')
    assert actions["Undo"].class_command == 'pyfiji.ij1.commands.Commands("undo")'


def test_the_file_column_is_empty_on_every_row():
    """`Menus.getJarFileForMenuEntry` (`:96-98`) has no analogue: there are no jars.

    The column is kept so the four measured widths still describe the table, and a
    blank column states the absence where three columns would hide it.
    """
    assert all(row[3] == "" for row in cf.populate_list(""))


# -- tier 3: the status line ---------------------------------------------------
def test_the_startup_line_keeps_ij1s_shape_with_true_fields():
    import sys

    line = imagej.startup_status()
    # The bit width is asserted for *this* interpreter, not as an alternation: a
    # mutation that inverted the test read `[32-bit]` and a `[(64|32)-bit]` pattern
    # accepted it.
    bits = "64" if sys.maxsize > 2 ** 32 else "32"
    assert re.match(r"^PyFiji \d+\.\d+\.\d+/1\.54p; Python \d+\.\d+\.\d+ "
                    r"\[" + bits + r"-bit\]; \d+ commands; 0 macros$", line), line
    assert f"{len(executer.COMMANDS)} commands" in line
    assert "ImageJ" not in line          # it does not claim to be ImageJ 2.14.0
    assert "Java" not in line            # nor to have a JVM


def test_the_command_count_comes_from_the_registry_and_not_a_constant():
    """ADR 0008's registry is the count's only source, so the two cannot drift.

    There are exactly ninety-one commands today. The literal is here rather than
    `len(executer.COMMANDS)` because a mutation replacing that call with a constant
    survived, and only a literal on this side can tell the two apart.

    **That the literal has now needed changing six times is the evidence the count is
    live** — 16 in #38, 41 in #39, 42 in #40, 53 in #41, 90 in #47, 91 in #61. A test
    whose number never moves while the registry grows is a test measuring the constant it
    was written to catch.

    The jump of thirty-seven was `File ▸ Open Samples`, the widest single-class surface
    in the tree: thirty `open01`-`open30` rows, `Cache Sample Images ` from
    `Menus.java:116`, and the six absolute-URL rows Fiji adds on ij1's own
    `URLOpener`. Not the whole submenu — its five `.ijm` macro rows are on screen and
    registered against nothing, because what ij1 names for them is a macro file and
    not a class.

    #61's one is `Open...`, and it is the first row in the registry whose behaviour
    depends on a **person**: everything before it opens a fixed thing.
    """
    assert "422 commands" in imagej.startup_status()
    executer.register("Mutation Probe", object)
    try:
        assert "423 commands" in imagej.startup_status()
    finally:
        del executer.COMMANDS["Mutation Probe"]
    assert "422 commands" in imagej.startup_status()


def test_the_window_shows_the_startup_line_when_asked(app):
    """`ImageJ.java:247` — and nothing called it, so removing the call survived."""
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    assert win.status.text() == ""
    win.show_startup_status()
    assert win.status.text() == imagej.startup_status()
    assert "commands;" in win.status.text()


def test_the_macro_count_keeps_ij1s_singular_branch():
    """`m.getMacroCount()==1?" macro":" macros"`, ImageJ.java:242.

    Always plural in practice — PyFiji has no macros — so the branch is asserted
    directly. A `" macros"` hard-coded as a plural would pass every reachable case
    and still not be ij1's rule.
    """
    assert imagej.startup_status(macro_count=1).endswith("1 macro")
    assert imagej.startup_status(macro_count=0).endswith("0 macros")
    assert imagej.startup_status(macro_count=2).endswith("2 macros")


@pytest.mark.parametrize("in_use, expected", [
    (0, "0K"),
    (1024, "1K"),
    (10000 * 1024 - 1, "9999K"),   # one byte under the threshold
    (10000 * 1024, "9MB"),         # and one byte over it, going DOWN
    (100 * 1048576, "100MB"),
])
def test_free_memory_switches_unit_at_ij1s_threshold(in_use, expected):
    """`inUse<10000*1024?inUse/1024L+"K":inUse/1048576L+"MB"`, IJ.java:931.

    The boundary is 10,240,000 bytes, **not** 10 MB, and both branches are integer
    division — so the figure jumps from `9999K` to `9MB` as the memory *rises*. ADR
    0005 reproduces Fiji's defects, and this is one.
    """
    assert free_memory(in_use, 0) == expected


def test_free_memory_computes_its_percentage_in_integers():
    """`double percent = inUse*100/max` — integer division before the assignment.

    So a true share of 1.9% reports `1`, and `//` is the transcription where `/`
    would give `1.9` and then print `2`.
    """
    assert free_memory(19 * 1048576, 1000 * 1048576) == "19MB of 1000MB (1%)"
    assert free_memory(1 * 1048576, 1000 * 1048576) == "1024K of 1000MB (<1%)"


def test_free_memory_degrades_when_the_ceiling_is_unknown():
    """`if (max>0L)`, IJ.java:933-937 — no ceiling, no percentage.

    ij1's own guard, and it is what makes this honest off Windows: `max_memory`
    returns 0 where it cannot read the machine, and the string loses its second
    half rather than inventing one.
    """
    # 15 MB, which is above the 10,240,000-byte threshold, so the MB branch runs and
    # what is being tested is the missing suffix rather than the unit. 5 MB would
    # have read `5120K` and quietly tested the other branch.
    assert free_memory(15 * 1048576, 0) == "15MB"
    assert free_memory(15 * 1048576, -1) == "15MB"


def test_the_click_readout_is_the_version_plus_the_memory(monkeypatch):
    """ImageJ.java:407 — `version()+IJ.freeMemory()`.

    **The concatenation is pinned with an injected figure, not two live reads**, which
    is a fix rather than a convenience: this test used to call `click_status()` and then
    `free_memory()` and compare, so it was asserting that the process's resident set had
    not moved between two calls. It held for four tickets and then failed about one full
    run in four, because #39's projection tests allocate hundreds of megabytes and
    pytest-randomly sometimes lands them next to this one. It passed every time under
    `-p no:randomly`, which is the shape of a flake worth fixing at the cause.

    Injecting is also strictly stronger. Two live reads agreed only by luck about the
    *suffix*; this pins the composition exactly, and the live call is checked separately
    for its shape — which is the part that can genuinely vary.
    """
    from pyfiji.ij1 import ij as ij_module

    monkeypatch.setattr(ij_module, "free_memory", lambda: "1234K of 5MB (1%)")
    assert imagej.click_status() == imagej.version() + "1234K of 5MB (1%)"

    monkeypatch.undo()
    live = imagej.click_status()
    assert live.startswith(imagej.version())
    assert re.fullmatch(r"\d+(K|MB)( of \d+MB \((<1|\d+)%\))?",
                        live[len(imagej.version()):]), live


# -- tier 4: the field's mechanism ---------------------------------------------
def test_the_field_holds_its_prompt_as_text_and_clears_it_on_focus(app):
    """`SwingSearchBar$2`'s two halves, measured rather than assumed.

    Fiji's field reports its prompt through `getText()` with a grey foreground, so
    the prompt is content. Focus clears it; losing focus with nothing typed puts it
    back.
    """
    from pyfiji.ui.status_bar import SearchBar

    field = SearchBar()
    assert field.text() == fsb.SEARCH_PLACEHOLDER
    assert field.showing_prompt()

    field.focusInEvent(_focus_event(True))
    assert field.text() == ""
    assert not field.showing_prompt()

    field.focusOutEvent(_focus_event(False))
    assert field.text() == fsb.SEARCH_PLACEHOLDER
    assert field.showing_prompt()


def test_a_typed_query_survives_losing_focus(app):
    """The other half of the same rule: only an *empty* field reverts."""
    from pyfiji.ui.status_bar import SearchBar

    field = SearchBar()
    field.focusInEvent(_focus_event(True))
    field.setText("8-bit")
    field.focusOutEvent(_focus_event(False))
    assert field.text() == "8-bit"
    assert not field.showing_prompt()


def test_the_field_is_set_in_flatlafs_face_and_not_ij1s(app):
    """Segoe UI 12, measured — and the point is that it differs from its neighbours.

    Fiji themes its Swing widgets FlatLaf while leaving ij1's AWT alone, so this one
    widget in the status row is in a different family and size from the label beside
    it. Asserted as a *difference* so that harmonising the row would fail here.
    """
    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    assert bar.search.font().families() == ["Segoe UI"]
    assert bar.search.font().pixelSize() == 12
    assert bar.label.font().pixelSize() == imagej.STATUS_FONT_SIZE == 13
    assert bar.search.font().families() != bar.label.font().families()


def test_typing_in_the_field_asks_for_a_search(app, qt_signal):
    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    seen = qt_signal(bar.search_requested)
    bar.search.focusInEvent(_focus_event(True))
    bar.search.setText("8-bit")
    bar.search._on_edited("8-bit")          # what textEdited delivers for a keystroke
    assert seen == ["8-bit"]


def test_the_finder_window_is_ij1s_and_not_fijis_dialog(app):
    """The divergence, pinned as a size rather than described in a comment.

    Fiji opens 816x339 of SciJava; this opens a table 640 px wide, which is
    `CommandFinder`'s own constant. If someone later reproduces Quick Search, this
    is the test that says the boundary moved.
    """
    from pyfiji.ui.command_finder import CommandFinderWindow

    window = CommandFinderWindow()
    assert window.windowTitle() == "Command Finder"
    assert window.width() == cf.TABLE_WIDTH
    assert (window.width(), window.height()) != (816, 339)
    # `len(...)` and not a literal, unlike the two count tests above: what this test
    # is for is the 640 px table against Fiji's 816x339 dialog, and a hard-coded row
    # count here only made three tests fail for one reason when #39 registered 25 more
    # commands.
    assert window.row_count() == len(executer.COMMANDS)
    window.search("undo")
    assert window.row_count() == 1


def test_the_run_button_actually_runs_the_selected_row(app):
    """Run reaches `executer.do_command`, the same threaded path a click takes.

    Added while planning the mutation run: nothing here exercised Run, so gutting
    `run_command` would have survived — a finder whose table is perfect and whose
    button does nothing.
    """
    from pyfiji.ui.command_finder import CommandFinderWindow

    WindowManager.reset()
    imp = ImagePlus.from_array("probe", _ramp16())
    WindowManager.set_current_image(imp)

    window = CommandFinderWindow()
    window.search("8-bit")
    # Three since #47: `8-bit`, `8-bit Color`, and `HeLa Cells (48-bit RGB)` — whose
    # `48-bit` contains `8-bit`, so the substring rule finds it and ij1's would too.
    # Row 0 is still `8-bit`, because ASCII sorts digits before letters.
    assert window.row_count() == 3
    window.table.selectRow(0)
    assert window.table.item(0, 0).text() == "8-bit"
    window._run_selected()
    assert window.last_thread is not None, "Run started a command thread"
    window.last_thread.join(10)
    assert not window.last_thread.is_alive()
    assert imp.image_type == 0, "the row ran and converted the image"


def test_run_with_nothing_selected_says_so(app):
    """`actionPerformed`'s guard, `:128-131` — ij1's own message, recorded not drawn."""
    from pyfiji.ui.command_finder import CommandFinderWindow

    window = CommandFinderWindow()
    # **The query had to move with #68.** It was `gaussian`, which matched nothing while
    # the registry was 91 hand-written rows and matches `filters09`/`filters10` now that
    # the tree comes out of `IJ_Props.txt`. A string no ij1 label and no menu path can
    # contain is what this test needs, so it says so rather than picking another real word.
    window.search("zznosuchcommandzz")               # 0 rows, so nothing selectable
    assert window.row_count() == 0
    IJ.logs.clear()
    window._run_selected()
    assert any("Please select a command to run" in line for line in IJ.logs)


def test_current_memory_reads_a_real_figure_on_this_platform():
    """The ctypes call is checked, not just its formatter.

    `current_memory` returns 0 both when the platform cannot answer and when the
    call is malformed — and it *was* malformed at first, because ctypes defaults a
    return type to `c_int` and truncated `GetCurrentProcess`'s -1 pseudo-handle. The
    click readout then said `0K` and every formatter test still passed, so this
    asserts the number rather than the string.
    """
    import sys

    from pyfiji.ij1.ij import current_memory, max_memory

    if not sys.platform.startswith("win"):
        pytest.skip("the ctypes path is Windows-only by design; ij1 degrades too")
    assert current_memory() > 1_000_000        # this interpreter is bigger than 1 MB
    assert max_memory() > current_memory()     # and the machine is bigger than it


def test_ctrl_l_focuses_the_field(app):
    """Fiji gives keycode 76 to `Focus Search Bar`, measured, and leaves
    `Find Commands…` unbound. So Ctrl+L reaches the field, not the finder.

    **The assertion is `focusWidget()`, not `hasFocus()`.** `hasFocus` is false
    unless the window is *active*, which it is not under a test runner, so the first
    version of this said `hasFocus() or not isActiveWindow()` — which is true for any
    implementation whatsoever, and a mutation that gutted `focus_search` sailed
    through it. `focusWidget()` reports the window's focus target regardless of
    activation, which is the thing actually being decided here.
    """
    from pyfiji.ui.main_window import MainWindow

    win = MainWindow()
    assert win._focus_search.key().toString() == "Ctrl+L"
    assert win.focusWidget() is not win.status_bar.search
    win.status_bar.focus_search()
    assert win.focusWidget() is win.status_bar.search


def test_clicking_the_status_bar_shows_the_version_and_memory(app):
    """`ImageJ.java:407`, the visible half of the click — and it had no test.

    `tests/test_undo.py` covers the same handler's `Undo.reset()`; nothing covered
    the readout, so deleting it survived. Both halves of one handler now have one
    assertion each.
    """
    from PySide6.QtCore import QEvent

    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    IJ.statuses.clear()
    # A bare QEvent, because the filter reads only `event.type()` — the same reason
    # `tests/test_undo.py` drives the other half of this handler that way. The
    # QMouseEvent overload that takes a position is deprecated in Qt 6 and the
    # non-deprecated one wants a QPointingDevice this proves nothing about.
    bar.eventFilter(bar.label, QEvent(QEvent.MouseButtonPress))
    assert IJ.statuses, "the press wrote a status message"
    assert IJ.statuses[-1] == imagej.click_status()
    assert IJ.statuses[-1].startswith("PyFiji ")
    assert "MB" in IJ.statuses[-1] or "K" in IJ.statuses[-1]


# -- tier 5: the monitor is inert, and the control proves the run happened ------
def test_the_task_monitor_stays_at_zero_through_a_real_command(app):
    """ADR 0013's decision, asserted the way the Fiji measurement earned it.

    **The control is the first assertion.** A monitor reading 0 after a command is
    worthless unless the command ran and reported progress — that is exactly the
    mistake the first Fiji probe made, sampling a filter that had already finished
    and concluding nothing. So this asserts ij1's own progress fired *and* that the
    monitor did not move.
    """
    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    WindowManager.reset()
    imp = ImagePlus.from_array("probe", _ramp16())
    WindowManager.set_current_image(imp)
    IJ.progress.clear()

    thread = executer.do_command("8-bit")
    thread.join(10)
    assert not thread.is_alive()

    assert IJ.progress, "the control: the command reported progress"   # it ran
    assert imp.image_type == 0, "the control: it converted to 8-bit"
    assert bar.task.value() == 0                                       # and this did not
    assert bar.task.isTextVisible() is False


def test_the_monitor_carries_fijis_measured_colours(app):
    from pyfiji.ui.status_bar import StatusBar

    bar = StatusBar()
    assert fsb.TASK_FG == (34, 133, 225)
    assert fsb.TASK_BG == (209, 209, 209)
    assert (bar.task.width(), bar.task.height()) == (fsb.TASK_W, fsb.TASK_H) == (20, 20)


# -- helpers -------------------------------------------------------------------
def _focus_event(gained):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QFocusEvent

    return QFocusEvent(QEvent.FocusIn if gained else QEvent.FocusOut)


def _menu_names():
    from pyfiji.ij1 import menus
    return menus.menu_bar()


def _ramp16():
    import numpy as np

    return np.arange(64 * 64, dtype=np.uint16).reshape(64, 64)




@pytest.fixture
def qt_signal():
    """Collect a signal's payloads into a list the test can assert on."""
    def collect(signal):
        seen = []
        signal.connect(seen.append)
        return seen
    return collect
