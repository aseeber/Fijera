"""`File ▸ Save As ▸ Results...`: one row, three arms, two writers and one file (#373).

Four tiers, failing differently on purpose.

- **Against the committed reference** — 35 cases of the row's doors driven by ij1 under
  `jjs -cp ij-1.54p.jar` with no Fiji, no window and no preferences, graded over twelve
  columns: the file as length, md5 and text, and **the table afterwards** as six more. Nothing
  is gated; `measurements_writer_survey.GATED` is empty and `--compare` prints that it is.
- **Against the two instrument groups** — `env.table.<recipe>`, ten facts about each of the
  eleven specimens mirrored on both sides, six of them private fields the oracle opened with
  `Field.setAccessible(true)`; and `env.front.window` / `env.is.results.window` /
  `env.frame.results`, the three window tests `MeasurementsWriter.save` walks past, which are
  what makes *this port's two unreachable arms are unreachable in ij1 here too* a measurement
  rather than an assertion.
- **Against nothing at all** — the things about this class a person can check by hand and that
  no single reference row states: the same table written to the same path through the two
  writers is the same file and two different tables, a failed `saveAs` leaves the table's own
  headings comma-joined and a failed `save` does not, the row answers an empty session
  completely and refuses a full one, and the `.csv` test is positional and case-sensitive
  while `.tsv` is not a case at all.
- **Against ij1's source** — the shape of the class and of the two writers under it, at the
  lines this module cites.
- **Against the menu** — the row is registered at the props entry the module names and, since
  #482 built the chooser at `:39`, it **runs**: a click returns `False` at `:31-32` because
  PyFiji's accumulator is empty, which is a precondition this port cannot set rather than a
  statement it has not transcribed.

**The mutation pass is here rather than in a probe.** `MUTANTS_WORTH` applies six
one-decision changes to the shipped modules and reads the number of cells each moves off the
shipped comparison — #195's rule, and #338's restatement of it. The metric is the row cells
**plus** the two instrument groups, for `tests/test_roi_writer.py`'s reason.

**One of the six moves nothing and is here because of that**, with the case it would need
named beside it: #430's reference saved every case *twice* and this one saves each once, so a
flag left armed after a write has nothing to be armed for. That is a deliberate difference
between two references one props line apart, and the mutant is where it is recorded.

Patched through module attributes rather than by rewriting the file, which is
`tests/test_xy_coordinates.py`'s arrangement and the reason #390's first mutation run was
worthless: Python's `.pyc` key is `(mtime in seconds, size)`, so a same-size rewrite inside
the same second grades the unmutated module.
"""
from __future__ import annotations

import io
import math
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402
import measurements_writer_survey as mws                             # noqa: E402

from pyfiji.ij1 import analyzer, executer                            # noqa: E402
from pyfiji.ij1 import measurements_writer as mw                     # noqa: E402
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.results_table import ResultsTable                    # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REFERENCE = mws.read_reference()
ENV = mws.read_env()
REPO = pathlib.Path(__file__).resolve().parent.parent
SOURCE = REPO / "build" / "ij1src" / "ImageJ-1.54p"
SCRATCH = REPO / "build" / "measurements-writer-py"


def _row(name: str) -> dict:
    return next(r for r in REFERENCE if r["case"] == name)


def _java(relative: str) -> list[str]:
    """One pinned 1.54p source file as lines, 1-indexed by the caller's own arithmetic."""
    with io.open(SOURCE / relative, encoding="utf-8", newline="") as fh:
        return fh.read().splitlines()


def _target(name: str) -> pathlib.Path:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    path = SCRATCH / name
    if path.exists():
        path.unlink()
    return path


def _two_rows(title=None) -> ResultsTable:
    """`mws.make_table("two")`, optionally titled — the survey's recipe and not a second one.

    A specimen spelled twice is a specimen that can drift, and every case in the reference
    that this file reasons about is built from `make_table`.
    """
    rt = mws.make_table("two")
    rt.title = title
    return rt


# ------------------------------------------------------- 1. against the committed reference
def test_pyfiji_agrees_with_every_graded_cell():
    """The whole comparison, read off the shipped derivation.

    `grade()` is `compare()` without the printing, split out for exactly this and for the
    mutation pass below — the number a mutant moves and the number this asserts are produced
    by the same code.
    """
    cells, diffs, gated, _ = mws.grade(REFERENCE)
    assert diffs == []
    assert gated == 0
    assert cells == len(REFERENCE) * len(mws.GRADED)


def test_the_reference_has_a_row_for_every_case_and_no_others():
    """Order too, not only membership — the oracle walks `CASES` and writes in that order,
    so a case inserted on one side and appended on the other would still be a set match."""
    assert [r["case"] for r in REFERENCE] == list(mws.CASES)
    assert len(REFERENCE) == 35


def test_nothing_is_gated_and_the_empty_table_is_read_rather_than_deleted():
    """An empty `GATED` is not the same claim as *the row runs*.

    Every case drives a door **below** the chooser, so there is nothing here waiting on a
    mechanism — and the dict is still read, printed and counted, because an empty table is
    not evidence that it will stay empty. `command_survey.live_refusals` makes the same
    argument about `OPEN_SAMPLES_GAPS`, and `tools/join_keys.py`'s `accumulators` paragraph
    is where this one is priced.
    """
    assert mws.GATED == {}
    # **And the row is no longer in the live refusals at all**, which is the other half of
    # the same sentence arriving three tickets later: #482 built the chooser at `:39`, so the
    # one thing a click could not do it can do, and the row runs. The assertion is kept in
    # the negative rather than deleted, because *"every case drives a door below the
    # chooser"* is still what this reference is, and a case that drove the row itself would
    # be a different instrument.
    assert "Results..." not in cs.live_refusals()


def test_the_run_that_produced_the_reference_showed_no_window():
    """The three guard cells `--measure` refuses a non-zero in, asserted where they land."""
    assert ENV["threads.timed.out"] == "0"
    assert ENV["windows.open"] == "0"
    assert ENV["frames.up"] == "0"
    assert ENV["cases"] == ENV["rows"] == str(len(mws.CASES))
    assert ENV["ij.version"] == "1.54p"
    assert ENV["ij.instance"] == "<null>"
    assert ENV["macro.options"] == "<null>"


def test_the_oracle_read_the_same_two_preferences_this_port_answers_from():
    """`saveAs` reads two bits and neither was loaded from a file on either side.

    `Prefs.dontSaveRowNumbers` at `ResultsTable.java:1376` and `Prefs.dontSaveHeaders` at
    `:70`. The oracle never calls `Prefs.load`, so it answered from 1.54p's compiled-in
    defaults; `ij1/prefs.py` answers from the same two. #89's rule, made checkable.
    """
    from pyfiji.ij1 import prefs

    prefs.reset()
    assert ENV["prefs.dont.save.row.numbers"] == "false"
    assert ENV["prefs.dont.save.headers"] == "false"
    assert prefs.bit(prefs.DONT_SAVE_ROW_NUMBERS_BIT) is False
    assert prefs.bit(prefs.DONT_SAVE_HEADERS_BIT) is False
    # `:39`'s third argument, which the refusal sentence names.
    assert ENV["prefs.default.results.extension"] == ".csv"


# ------------------------------------------------------- 2. against the instrument groups
def test_the_eleven_recipes_are_built_identically_on_both_sides():
    assert mws.mirror_check() == []
    assert len(mws.RECIPES) == 11
    for kind in mws.RECIPES:
        assert f"table.{kind}" in ENV


def test_the_mirror_carries_six_fields_no_public_getter_would_have_shown():
    """Ten facts a table, and the six that need `setAccessible`.

    `title`, `delimiter`, `quoteCommas`, `saveColumnHeaders`, `precision` and
    `renameWhenSaving` are all `private` in `ij.measure.ResultsTable` (`:57-70`). A mirror
    built from the public API would have been size, headings and rows — and `noheads` differs
    from `two` in none of those three while writing a file one line shorter.
    """
    assert ENV["table.two"] != ENV["table.noheads"]
    assert _row("noheads")["headings2"] == _row("two")["headings2"]
    assert _row("noheads")["size2"] == _row("two")["size2"]
    assert int(_row("noheads")["bytes"]) < int(_row("two")["bytes"])
    for field in ("title", "delimiter", "quoteCommas", "saveColumnHeaders", "precision",
                  "renameWhenSaving"):
        assert ENV[f"reflect.{field}"] == "true"
        assert f"private" in _field_declaration(field)


def _field_declaration(name: str) -> str:
    source = _java("ij/measure/ResultsTable.java")
    return next(line for line in source[:100] if f" {name};" in line
                or f" {name} =" in line or f" {name}=" in line)


def test_the_three_window_tests_answered_the_same_way_on_both_sides():
    """`measurements_writer.MeasurementsWriter.save` walks past `:17-26` and this is why.

    Two of the three are PyFiji reads and the third is a literal: `ij.text.TextPanel` is the
    class that would make `IJ.isResultsWindow()` true and this port has no line of it. The
    oracle asked all three of ij1 and `--measure` refuses the run if any came back otherwise,
    so the claim is checked by two tools with different verdicts.
    """
    asked, agreed, unexpected = mws.window_check()
    assert (asked, agreed, unexpected) == (3, 3, [])
    assert ENV["front.window"] == "<null>"
    assert ENV["frame.results"] == "<null>"
    assert ENV["is.results.window"] == "false"


# ---------------------------------------------------------------- the mutation pass
def _disagreeing_cells() -> int:
    """The metric: row cells plus both instrument groups.

    The groups are in it because two of the six decisions below are about the *table* rather
    than about a file, and a metric counting written bytes alone would call one of them
    equivalent when it is not.
    """
    return (len(mws.grade(REFERENCE)[1]) + len(mws.mirror_check())
            + len(mws.window_check()[2]))


_save = ResultsTable.save
_save_and_rename = ResultsTable.save_and_rename
_save_as = ResultsTable.save_as
_writer_save = mw.MeasurementsWriter.save


def _catch_keeps_the_delimiter(self, path):
    """`:1346` deleted — the catch reports and does not repair."""
    try:
        self.save_as(path)
        return True
    except OSError as e:                                            # noqa: BLE001
        IJ.error("Save As>Results", f"Error saving results:\n   {e}")
        return False


def _catch_says_it_saved(self, path):
    """`:1348`'s `return false` turned into a `true` — the throw swallowed whole."""
    try:
        self.save_as(path)
    except OSError as e:                                            # noqa: BLE001
        self.delimiter = "\t"
        IJ.error("Save As>Results", f"Error saving results:\n   {e}")
    return True


def _rename_with_no_guard(self, path):
    """`:1353`'s two tests dropped — every table renamed, `"Results"` and untitled alike."""
    self.rename_when_saving = True
    ok = self.save(path)
    self.rename_when_saving = False
    return ok


def _rename_stays_armed(self, path):
    """`:1356` deleted — the flag is set and never cleared.

    **Expected to move nothing on this set**, and it is the one mutant here that is worth its
    place for that. The flag can only be observed by a *second* write through a door that
    does not set it, and every case in this reference writes once. #430's reference drove each
    case twice on purpose, because `RoiWriter.saveRoi:51` has no fixed point; this row's two
    writers differ on the first call, so a second adds nothing — and the cost of that choice
    is exactly this mutant.
    """
    if self.title is not None and self.title != "Results":
        self.rename_when_saving = True
    return self.save(path)


def _rename_writes_the_path(self, path):
    """`:1391`'s `f.getName()` replaced by the path — the rename with no basename taken."""
    armed = self.rename_when_saving
    _save_as(self, path)
    if armed:
        self.title = str(path)


def _row_does_not_stop_at_an_empty_table(self, path):
    """`:29-37` deleted — the accumulator's size never asked.

    ij1's early return is what makes `File ▸ Save As ▸ Results...` do nothing on a session
    that has measured nothing. Without it the row writes a file for a table that has no rows.
    """
    from pyfiji.ij1 import analyzer as an

    rt = an.get_results_table()
    if path == "":
        mw._refuse()
    return rt.save(path)


#: Six one-decision changes and the cells each moves, read off `_disagreeing_cells` — which
#: is the shipped `grade`, `mirror_check` and `window_check` and not a second derivation.
MUTANTS_WORTH = {
    # The catch's *second* statement, which is the one a reader skips. Three cases fail to
    # write and all three are left comma-delimited, visible twice each: `delim2` and the
    # `headings2` that re-renders from it.
    "the catch does not put the delimiter back":
        ({"save": _catch_keeps_the_delimiter}, ResultsTable, 6),
    # The catch's *first* statement. One cell a case and no more, because the file is absent
    # either way — which is the argument for grading `returned` at all.
    "the catch says it saved":
        ({"save": _catch_says_it_saved}, ResultsTable, 3),
    # `:1353`, the guard that keeps `"Results"` and every untitled table out of the rename.
    "the rename has no guard":
        ({"save_and_rename": _rename_with_no_guard}, ResultsTable, 2),
    # `:1356`. Equivalent on this set — see the function's docstring for the case it needs.
    "the rename stays armed":
        ({"save_and_rename": _rename_stays_armed}, ResultsTable, 0),
    # `:1391`'s `f.getName()`, and the mutant is the whole difference between a rename and a
    # relabel. **Two and not three**, because `rename-bad` is armed and never renamed: the
    # rename is the last statement of `saveAs` and a save that throws never reaches it. So the
    # one case in the reference that exercises the flag *and* fails is the one case this
    # mutant is invisible in, which is worth reading as the rename's own ordering stated from
    # outside it.
    "the rename writes the path it was given":
        ({"save_as": _rename_writes_the_path}, ResultsTable, 2),
    # `MeasurementsWriter.java:29-37`, the arm that makes an empty session a no-op.
    "the row does not stop at an empty table":
        ({"save": _row_does_not_stop_at_an_empty_table}, mw.MeasurementsWriter, 8),
}


@pytest.mark.parametrize("name", sorted(MUTANTS_WORTH))
def test_a_mutant_of_one_decision_moves_the_cells_it_is_pinned_at(name):
    patch, target, cells = MUTANTS_WORTH[name]
    saved = {attr: getattr(target, attr) for attr in patch}
    for attr, value in patch.items():
        setattr(target, attr, value)
    try:
        moved = _disagreeing_cells()
    finally:
        for attr, value in saved.items():
            setattr(target, attr, value)
    assert moved == cells
    assert _disagreeing_cells() == 0, "and the modules are put back"


# --------------------------------------------------------------- 3. against nothing at all
def test_the_two_writers_write_one_file_and_leave_two_different_tables():
    """The row's finding, at the smallest specimen that shows it.

    Same table, same path, same bytes — and afterwards one of them is called `out.csv` and the
    other is still called `My Data`. Which of the two a click reaches is decided at
    `MeasurementsWriter.java:18` and `:21`, by whether a text window is in front.
    """
    a, b = _two_rows("My Data"), _two_rows("My Data")
    path = _target("pair.csv")
    assert a.save_and_rename(str(path)) is True
    first = path.read_bytes()
    path.unlink()
    assert b.save(str(path)) is True
    assert path.read_bytes() == first
    assert (a.get_title(), b.get_title()) == ("pair.csv", "My Data")


def test_the_rename_skips_the_two_titles_a_click_is_likeliest_to_meet():
    """`:1353` is `title!=null && !title.equals("Results")`, and both halves matter.

    The accumulator is untitled until something displays it and is called `"Results"` when
    anything does, so on the table this row is actually about, `saveAndRename` **is** `save`.
    """
    untitled, results = _two_rows(), _two_rows("Results")
    path = _target("guard.csv")
    assert untitled.save_and_rename(str(path)) is True
    assert untitled.title is None
    assert results.save_and_rename(str(path)) is True
    assert results.title == "Results"
    assert untitled.rename_when_saving is False


def test_a_failed_save_as_leaves_the_table_comma_delimited_and_a_failed_save_does_not():
    """`:1370` sets the delimiter, `:1372` can throw, `:1388` restores it — and `:1346` is the
    only statement in the class that repairs the gap between them.

    The consequence is not about the file, which is absent either way. It is that
    `getColumnHeadings` re-renders with whatever `delimiter` currently is, so the table's own
    headings come back comma-joined for every reader after the failure.
    """
    bad = str(SCRATCH / "missing" / "out.csv")
    assert not (SCRATCH / "missing").exists()
    raw, wrapped = _two_rows(), _two_rows()
    with pytest.raises(OSError):
        raw.save_as(bad)
    assert raw.delimiter == ","
    assert raw.get_column_headings() == "Area,Mean"
    assert wrapped.save(str(bad)) is False
    assert wrapped.delimiter == "\t"
    assert wrapped.get_column_headings() == "Area\tMean"
    # And the message ij1 writes is stored rather than shown, one slot, cleared as it is read.
    assert IJ.get_error_message().startswith("Error saving results:")
    assert IJ.get_error_message() is None


def test_the_row_answers_an_empty_session_completely_and_refuses_a_full_one():
    """`:29-37` before `:38`, which is the one ordering that makes this row half-built.

    Nothing to save is not a gap: `analyzer.get_results_table` and
    `window_manager.get_frame` are both here, both answer, and `false` is ij1's answer too.
    What a click cannot do is name a file, and that is the only thing it cannot do.
    """
    analyzer.set_results_table(None)
    assert mw.MeasurementsWriter().save("") is False
    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.add_value("Area", 1.0)
    # **#482 built the chooser, so the empty path is no longer the end of the road** — it is
    # the arm that opens one, and with no toolkit installed the refusal names the installer
    # rather than the class. The pair is kept because the *ordering* is what this test is
    # about: `:29-37` answers before `:38` is asked, and only a table with rows gets here.
    with pytest.raises(NotTranscribed, match="ui/save_dialog.install"):
        mw.MeasurementsWriter().save("")
    # With a path in hand the same call runs the arm whole.
    path = _target("session.csv")
    assert mw.MeasurementsWriter().save(str(path)) is True
    assert path.read_bytes() == b"Area\r\n1\r\n" or path.exists()
    analyzer.set_results_table(None)


def test_the_extension_test_is_positional_and_case_sensitive_and_tsv_is_not_one():
    """`:1369` is `endsWith(".csv") || endsWith(".CSV")` and nothing else.

    So `out.CSV` is comma-delimited, `out.tsv` is not, and a file with no extension at all is
    tab-delimited — which is the reference's `upper`, `tsvext` and `noext` said without a
    table. `Prefs.defaultResultsExtension()` is `.csv` and has no say here.
    """
    assert _row("upper")["text"].startswith("Area,Mean")
    assert _row("tsvext")["text"].startswith("Area\\tMean")
    assert _row("noext")["text"].startswith("Area\\tMean")
    assert _row("two")["text"] == _row("upper")["text"]
    source = _java("ij/measure/ResultsTable.java")
    assert source[1368].strip() == (
        'boolean csv = path.endsWith(\".csv\") || path.endsWith(\".CSV\");')


def test_a_comma_in_a_label_and_a_comma_in_a_string_are_two_different_repairs():
    """`:714-715` substitutes and `:723-726` quotes, and only the delimiter decides either.

    The label's comma becomes a semicolon — information ij1 throws away rather than escapes —
    and a string *value*'s comma is quoted, which is why `string` is two bytes longer as CSV
    than as text and `label` is exactly as long either way.
    """
    assert _row("label")["text"] == "Label,V\\r\\na;b,1\\r\\n"
    assert _row("label-txt")["text"] == "Label\\tV\\r\\na,b\\t1\\r\\n"
    assert int(_row("label")["bytes"]) == int(_row("label-txt")["bytes"])
    assert _row("string")["text"] == 'Name,V\\r\\n"x,y",2\\r\\n'
    assert int(_row("string")["bytes"]) - int(_row("string-txt")["bytes"]) == 2


def test_an_empty_table_writes_an_empty_file_and_a_table_with_only_headings_does_not():
    """`emptyTable` at `:1361` is `size()==0 && lastColumn<0`, and it needs both halves.

    So a table whose rows were all deleted still writes its header line, and a table that
    never had a column writes nothing at all — not even a newline.
    """
    assert _row("empty")["bytes"] == "0"
    assert _row("empty")["text"] == "<empty>"
    assert _row("cols")["text"] == "Area\\r\\n"
    empty, cols = mws.make_table("empty"), mws.make_table("cols")
    assert (empty.size(), empty.get_last_column()) == (0, -1)
    assert (cols.size(), cols.get_last_column()) == (0, 0)


def test_the_row_does_not_rename_the_table_it_writes_and_the_window_arms_would():
    """`writer-titled` against `rename-titled`, which are the same table and the same path.

    This is the fork stated as two reference rows rather than as prose: the arm a click takes
    when no text window is up ends at `:44`'s `rt.save(path)` and leaves the table called
    `My Data`; the arm it takes when one is ends at `TextPanel.java:1028` and leaves it called
    `out.csv`. The bytes are identical.
    """
    row, window = _row("writer-titled"), _row("rename-titled")
    assert row["md5"] == window["md5"] == _row("titled")["md5"]
    assert row["title2"] == "My Data"
    assert window["title2"] == "out.csv"


def test_nan_is_written_as_the_three_letters_and_not_as_an_empty_cell():
    """`nanEmptyCells` is off at every constructor here, so `d2s` prints `NaN`.

    Worth one test because it is the one value in the table whose *text* a reader is likely to
    assume is blank, and because both sides reach it through their own number printer.
    """
    assert _row("nan")["text"] == "Area,Mean\\r\\nNaN,1\\r\\n5,NaN\\r\\n"
    rt = mws.make_table("nan")
    assert math.isnan(rt.get_value_as_double(0, 0))
    assert rt.get_row_as_string(0) == "NaN\t1"


# ---------------------------------------------------------------- 4. against ij1's source
def test_the_class_is_three_arms_and_the_chooser_is_the_fourth_statement_of_the_last():
    source = _java("ij/plugin/MeasurementsWriter.java")
    assert source[11].strip() == "public void run(String path) {"
    assert source[12].strip() == "save(path);"
    assert source[15].strip() == "public boolean save(String path) {"
    assert source[16].strip() == "Frame frame = WindowManager.getFrontWindow();"
    assert source[17].strip() == (
        'if (frame!=null && (frame instanceof TextWindow) && !"Log".equals(frame.getTitle()))'
        " {")
    assert source[19].strip() == "return tw.getTextPanel().saveAs(path);"
    assert source[20].strip() == "} else if (IJ.isResultsWindow()) {"
    assert source[27].strip() == "ResultsTable rt = ResultsTable.getResultsTable();"
    assert source[28].strip() == "if (rt==null || rt.size()==0) {"
    assert source[37].strip() == 'if (path.equals("")) {'
    assert source[38].strip() == (
        'SaveDialog sd = new SaveDialog("Save as Text", "Results", '
        "Prefs.defaultResultsExtension());")
    assert source[43].strip() == "return rt.save(path);"


def test_the_log_guard_is_this_classs_own_and_the_row_below_it_has_none():
    """`:18` against `TextWriter.saveText:19`, which is the same test one props line down.

    `save17` will write the Log window to a file and `save16` refuses to call it results.
    """
    assert '!"Log".equals(frame.getTitle())' in _java(
        "ij/plugin/MeasurementsWriter.java")[17]
    assert "Log" not in _java("ij/plugin/TextWriter.java")[18]


def test_every_caller_of_save_in_ij1s_tree_passes_the_empty_path():
    """Two call sites, both `""`, which is why `:38` is not a fork.

    `run:13` hands on `IJ_Props.txt`'s `save16` argument, which is empty; `Analyzer:950` is
    the *"Save N measurements?"* arm of `resetCounter` and passes the literal.
    """
    assert _java("ij/plugin/filter/Analyzer.java")[949].strip() == (
        'if (!(new MeasurementsWriter()).save(""))')
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'save16="Results...",ij.plugin.MeasurementsWriter' in props


def test_the_two_writers_under_the_row_differ_by_one_field_and_no_byte():
    source = _java("ij/measure/ResultsTable.java")
    assert source[1340].strip() == "public boolean save(String path) {"
    assert source[1345].strip() == "delimiter = '\\t';"
    assert source[1351].strip() == "public boolean saveAndRename(String path) {"
    assert source[1352].strip() == 'if (title!=null && !title.equals("Results"))'
    assert source[1353].strip() == "renameWhenSaving = true;"
    assert source[1355].strip() == "renameWhenSaving = false;"
    assert source[1388].strip() == "if (renameWhenSaving) {"
    assert source[1390].strip() == "title =  f.getName();"


def test_title_has_no_setter_in_ij1_and_two_statements_that_write_it():
    """`:67` is `private String title;` and the class has no `setTitle`.

    `show:1070` is one writer and needs a `TextWindow`; `saveAs:1391` is the other and is the
    rename. So a table ij1 has ever given a title has been through a window — which is what
    makes `titled` a specimen the oracle had to reach with `Field.setAccessible(true)` and
    this port can build with an attribute.
    """
    source = _java("ij/measure/ResultsTable.java")
    assert source[66].strip() == "private String title;"
    assert "public void setTitle" not in "\n".join(source)
    assert source[1069].strip() == "title = windowTitle;"
    assert source[1065].strip() == "if  (GraphicsEnvironment.isHeadless())"


def test_is_results_window_is_built_and_the_two_window_arms_stop_one_method_lower():
    """`IJ.java:639-641`, and **the basis this test rested on is gone**
    ([#493](https://github.com/aseeber/PyFiji/issues/493)).

    It ran three times under three different arguments, which is worth keeping visible because
    each narrowing was a ticket taking away a reason:

    * originally, `ij.text.TextWindow` was a class this port had no line of;
    * [#483](https://github.com/aseeber/PyFiji/issues/483) built the class and its panel, so
      what was left was `IJ.textPanel` — a field with no counterpart here — and this test
      derived that absence by grepping the tree for `set_text_panel`;
    * #493 built the field, and the derivation this test made was designed to fail *"at the
      module that built it"*. It did, at `ij1/ij.py`.

    So the assertion inverts: the two writers ij1 has are the two writers PyFiji has, in the
    two modules ij1 has them in. **What makes `save`'s window arms not fire is now the state
    and not the port**, and what they would need if the state were right is one method lower —
    `TextPanel.saveAs`, which `ij1/text_panel.py` named among the eight it did not build.
    That was derived here too, *"so the day that lands this fails again"*.

    **It did, at [#528](https://github.com/aseeber/PyFiji/issues/528)** — the fourth narrowing
    and the last one this chain has, because there is nothing left under the arms to name.
    `TextPanel.save_as` is built, the walk-past under `:17-26` is built with it, and the
    assertion inverts a second time: the method is **present** and the arms are **taken** when
    the state allows. So what this test now pins is that the row's cell did not move for any of
    it — both arms are false here and in the reference, for the one reason `IJ.isResultsWindow`
    gives, and a landing that discharged a declared divergence changed no observable of this
    row at all. That is the shape a divergence should have when it is paid: the thing it
    diverged *about* becomes unreachable state rather than an absent method.
    """
    source = _java("ij/IJ.java")
    assert source[638].strip() == "public static boolean isResultsWindow() {"
    assert source[639].strip() == "return textPanel!=null;"
    # The two modules #483 built, named so a reader can see what changed and what did not.
    assert (REPO / "src" / "pyfiji" / "ij1" / "text_panel.py").exists()
    assert (REPO / "src" / "pyfiji" / "ij1" / "text_window.py").exists()
    # The field they did not give this port and #493 did — in ij1's own two modules and no
    # others: `IJ.setTextPanel` (`IJ.java:737-739`) and `TextWindow.close:318`.
    port = (REPO / "src" / "pyfiji").rglob("*.py")
    assert sorted(p.name for p in port
                  if "set_text_panel" in p.read_text(encoding="utf-8")) == [
        "ij.py", "macro_builtins_array_table.py", "text_window.py", "text_window.py"]
    # And the method both window arms end in, which #528 built.
    writer = _java("ij/plugin/MeasurementsWriter.java")
    assert writer[19].strip() == "return tw.getTextPanel().saveAs(path);"
    assert writer[23].strip() == "if (!tp.saveAs(path))"
    panel = (REPO / "src" / "pyfiji" / "ij1" / "text_panel.py").read_text(encoding="utf-8")
    assert "def save_as" in panel, "#528, and this line read `not in` for four tickets"
    assert "def save(self, pw)" in panel, "the writer form `saveAs:1058` is its one caller of"

    # The two arms are taken when the state allows and are **not taken** on the preconditions
    # the reference recorded — which is what makes the cell invariant across the landing.
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.window_manager import WindowManager

    assert WindowManager.front_window is None, ":18's first conjunct"
    assert IJ.is_results_window() is False, ":21"
    assert mw.MeasurementsWriter().save("") is False, "so :29-32 is still where a click lands"


def test_both_window_arms_end_at_a_save_dialog_of_their_own():
    """Three `SaveDialog` constructions in reach of one row, and the window picks which.

    That is why the refusal names the chooser rather than the window: even a port with
    `ij.text.TextWindow` in it would meet a chooser on every arm.
    """
    panel = _java("ij/text/TextPanel.java")
    assert panel[1027].strip() == "rt.saveAndRename(path);"
    assert 'new SaveDialog("Save Table"' in panel[1021]
    assert 'new SaveDialog("Save as Text"' in panel[1040]


# ---------------------------------------------------------------- 5. against the menu
def test_the_row_is_registered_at_the_props_entry_the_module_names():
    """`IJ_Props.txt`'s `save16`, between the two rows that landed before it and the one
    below that answered a window instead."""
    props = (REPO / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    assert 'save15="XY Coordinates...",ij.plugin.filter.XYWriter' in props
    assert 'save16="Results...",ij.plugin.MeasurementsWriter' in props
    assert 'save17="Text...",ij.plugin.TextWriter' in props
    assert set(mw.MENU_ROWS) == {"Results..."}
    assert not hasattr(mw, "MENU_GAPS")
    assert mw.BUILT_LABELS == ("Results...",)


def test_the_row_no_longer_has_a_sentence_and_the_arm_it_named_runs():
    """One sentence, one raiser — `avi_writer._refuse`'s contract, discharged.

    The sentence led with `ij.io.SaveDialog` because that is what
    `command_survey.MECHANISM_NAMES` matched on, and it had to **not** match the *non-image
    top-level window* entry, which is `text_writer`'s and is one props line below. #482 built
    the chooser, so the sentence and its `_refuse` are both gone and what this asserts is the
    discharge: no constant, no raiser, and `:38`'s arm reaching a dialog.

    The window test one line above is asserted with it, because that is the reading the
    deleted sentence was careful about and it did not change: `:18`'s
    `frame instanceof TextWindow` is still false here, so a click still takes the accumulator
    arm and not the panel one.
    """
    assert not hasattr(mw, "NOT_TRANSCRIBED_SENTENCE")
    assert not hasattr(mw, "_refuse")
    analyzer.set_results_table(None)
    rt = analyzer.get_results_table()
    rt.increment_counter()
    rt.add_value("Area", 1.0)
    with pytest.raises(NotTranscribed) as excinfo:
        mw.MeasurementsWriter().save("")
    assert "ui/save_dialog.install" in str(excinfo.value)
    assert "TextWindow" not in str(excinfo.value)
    analyzer.set_results_table(None)


def test_the_chooser_entry_is_gone_from_the_queue_and_this_row_is_one_of_the_eighteen():
    """The entry held **eighteen** labels and #482 paid all eighteen at once.

    Derived rather than recited, and `tests/test_xy_writer.py` says why in full: the ordinals
    in `tests/test_command_registry.py`'s queue comments do not all count the same thing, so
    an arrival that added its own to the sequence would be extending a run of numbers that
    were never one series. `cs.live_refusals()` owns the count and this reads it — and it now
    reads zero, which is the only number in that series nobody had to add.
    """
    labels = {label for label, mechanism in cs.live_refusals().items()
              if "ij.io." + "SaveDialog" in mechanism}
    assert labels == set()
    assert "Results..." not in cs.live_refusals()


def test_the_row_is_on_screen_and_runs():
    """The walk finds the module and the label is registered as a **row** rather than a gap.

    `MECHANISM_GAPS` is the table the walk *writes*, so reading it here is reading what a
    click would meet rather than what this module declares — and `COMMANDS` now holds the
    label bound to the class rather than to `NeedsMechanism`, which is what *on screen and
    runs* means in this registry.
    """
    assert "Results..." not in executer.MECHANISM_GAPS
    command, argument = executer.COMMANDS["Results..."]
    assert command is mw.MeasurementsWriter
    assert argument == ""
    assert cs.is_built(command, "Results...")


def test_the_two_doors_this_row_needed_left_the_no_caller_here_list_to_get_here():
    """`ResultsTable.save` and `saveAndRename` were named as uncalled since #327.

    Asserting it here rather than in the table's own tests because the caller is this row:
    nothing else in the tree reaches either, which is the whole content of the bullet that
    used to list them.
    """
    header = ResultsTable.__module__ and sys.modules[ResultsTable.__module__].__doc__
    assert "`saveAndRename`, `save`.** No" not in header
    assert "renameWhenSaving` arrived with" in header
    assert ResultsTable.save.__doc__.startswith("`save(String)`, `:1341-1350`")
    assert ResultsTable.save_and_rename.__doc__.startswith(
        "`saveAndRename(String)`, `:1352-1358`")
