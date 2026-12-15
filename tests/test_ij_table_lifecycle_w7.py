"""Headless IJ1 TextWindow lifecycle, using the pinned three-jar driver."""

import sys

import pytest


@pytest.fixture
def runner(monkeypatch):
    # The CLI sets this flag at import. Restore it after the test.
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    from benchmarks import ij_conformance

    return ij_conformance


def test_close_hook_is_guarded_against_source_line_drift(runner):
    # Functions.java:3376 is inside the non-image pattern branch, with wm and
    # pattern still in scope. Javassist can silently pick the nearest line.
    js = runner._DRIVER_JS
    assert 'getDeclaredMethod("close").insertAt(3376,' in js
    assert "if (closeLine != 3376) throw" in js
    assert "wm.match(key, pattern)" in js


@pytest.fixture
def macro(runner, tmp_path):
    def run(code):
        with runner.open_engine(core_only=True) as engine:
            result = runner.run_ij1_source("setBatchMode(true);\n" + code, tmp_path, engine)
        assert not runner._driver_errors(result), result
        assert "lifecycle-ok" in result["patch"] and "rw=headless-tables-ok" in result["patch"]
        return result

    return run


@pytest.mark.fiji_live
def test_overlay_measure_replaces_named_and_front_results(macro):
    result = macro("""
        newImage("sample", "8-bit black", 12, 12, 1);
        run("Set Measurements...", "area redirect=None decimal=3");
        run("Measure");
        makeRectangle(0, 0, 3, 3);
        Overlay.addSelection("yellow");
        makeRectangle(4, 4, 4, 5);
        Overlay.addSelection("cyan");
        Overlay.measure;
        print("METRIC count=" + nResults);
        print("METRIC named=" + Table.size("Results"));
        print("METRIC area=" + Table.get("Area", 0, "Results"));
        print("METRIC front=" + Table.get("Area", 0));
        IJ.renameResults("OverlayData");
        print("METRIC saved=" + Table.get("Area", 1, "OverlayData"));
        print("METRIC detached=" + nResults);
        close();
    """)
    assert not result["err"], result
    assert result["metrics"] == {
        "count": "2", "named": "2", "area": "9", "front": "9", "saved": "20", "detached": "0",
    }


@pytest.mark.fiji_live
def test_overlay_measure_discards_pending_update_to_old_results(macro):
    result = macro("""
        newImage("sample", "8-bit black", 12, 12, 1);
        Table.create("Results");
        Table.set("X", 0, 1);
        Table.set("X", 1, 2);
        makeRectangle(0, 0, 3, 3);
        Overlay.addSelection("yellow");
        Overlay.measure;
        print("METRIC count=" + nResults);
        close();
    """)
    assert not result["err"], result
    assert result["metrics"] == {"count": "1"}
    assert result["diag"]["n_results"] == 1


@pytest.mark.fiji_live
def test_get_result_reads_renamed_front_without_reattaching_it(macro):
    result = macro("""
        newImage("sample", "8-bit black", 12, 12, 1);
        run("Set Measurements...", "area redirect=None decimal=3");
        run("Measure");
        IJ.renameResults("Data");
        print("METRIC area=" + getResult("Area", 0));
        print("METRIC count=" + getValue("results.count"));
        print("METRIC detached=" + nResults);
        close();
    """)
    assert not result["err"], result
    assert result["metrics"] == {"area": "144", "count": "1", "detached": "0"}


@pytest.mark.fiji_live
def test_close_front_finds_remaining_tables_in_window_order(macro):
    result = macro("""
        Table.create("First");
        Table.set("X", 0, 7);
        Table.create("A");
        Table.set("X", 0, 8);
        IJ.renameResults("First", "Z");
        Table.create("B");
        close("B");
        print("METRIC first=" + Table.title);
        print("METRIC value=" + Table.get("X", 0));
        close("Z");
        print("METRIC second=" + Table.title);
        print("METRIC remaining=" + Table.get("X", 0));
    """)
    assert not result["err"], result
    assert result["metrics"] == {"first": "Z", "value": "7", "second": "A", "remaining": "8"}


@pytest.mark.fiji_live
def test_measure_append_preserves_front_for_one_argument_rename(macro):
    result = macro("""
        newImage("sample", "8-bit black", 12, 12, 1);
        run("Set Measurements...", "area redirect=None decimal=3");
        run("Measure");
        Table.create("B");
        Table.set("Area", 0, 7);
        run("Measure");
        IJ.renameResults("C");
        print("METRIC count=" + nResults);
        print("METRIC renamed=" + Table.get("Area", 0, "C"));
        print("METRIC system=" + getResult("Area", 0));
        close();
    """)
    assert not result["err"], result
    assert result["metrics"] == {"count": "2", "renamed": "7", "system": "144"}


@pytest.mark.fiji_live
def test_measure_detaches_each_batch_and_rename_replaces_results(macro):
    result = macro("""
        newImage("sample", "8-bit black", 12, 12, 1);
        run("Set Measurements...", "area redirect=None decimal=3");
        Table.create("Other");
        makeRectangle(0, 0, 2, 3);
        run("Measure");
        IJ.renameResults("A");
        print("METRIC detached=" + nResults);
        makeRectangle(0, 0, 4, 5);
        run("Measure");
        IJ.renameResults("Results", "B");
        print("METRIC second=" + nResults);
        run("Measure");
        IJ.renameResults("A", "Results");
        print("METRIC size=" + nResults);
        print("METRIC area=" + getResult("Area", 0));
        print("METRIC front=" + Table.get("Area", 0));
        print("METRIC b=" + Table.get("Area", 0, "B"));
        close();
    """)
    assert not result["err"], result
    assert result["metrics"] == {
        "detached": "0", "second": "0", "size": "1", "area": "6", "front": "6", "b": "20",
    }


@pytest.mark.fiji_live
def test_front_follows_reuse_show_rename_and_close(macro):
    result = macro("""
        Table.create("A");
        Table.create("B");
        Table.set("X", 0, 20);
        Table.create("A");
        Table.set("X", 0, 10);
        print("METRIC reused=" + Table.get("X", 0, "A"));
        IJ.renameResults("C");
        print("METRIC renamed=" + Table.title);
        Table.create("Results");
        Table.set("X", 0, 30);
        print("METRIC created=" + nResults);
        Table.update("B");
        updateResults();
        print("METRIC shown=" + Table.get("X", 0));
        Table.update("C");
        close("B");
        print("METRIC cached=" + Table.get("X", 0));
        close("c");
        print("METRIC fallback=" + Table.get("X", 0));
        IJ.renameResults("Saved");
        print("METRIC saved=" + Table.get("X", 0, "Saved"));
        IJ.renameResults("Saved", "Results");
        close("Results");
        print("METRIC cleared=" + nResults);
    """)
    assert not result["err"], result
    assert result["metrics"] == {
        "reused": "10", "renamed": "C", "created": "1", "shown": "30",
        "cached": "10", "fallback": "30", "saved": "30", "cleared": "0",
    }


@pytest.mark.fiji_live
def test_pending_update_does_not_restore_displaced_results_at_macro_exit(macro):
    result = macro("""
        Table.create("Incoming");
        Table.set("X", 0, 10);
        Table.create("Results");
        Table.set("X", 0, 20);
        Table.set("X", 1, 30);
        IJ.renameResults("Incoming", "Results");
    """)
    assert not result["err"], result
    assert result["diag"]["n_results"] == 1


@pytest.mark.fiji_live
def test_image_close_and_star_leave_tables_open(macro):
    result = macro("""
        newImage("sample", "8-bit black", 4, 4, 1);
        Table.create("Keep");
        Table.set("X", 0, 42);
        close();
        close("*");
        print("METRIC value=" + Table.get("X", 0, "Keep"));
    """)
    assert not result["err"], result
    assert result["metrics"] == {"value": "42"}


@pytest.mark.fiji_live
@pytest.mark.parametrize(("action", "message"), [
    ('IJ.renameResults("Old", "New"); print(Table.size("Old"));', '"Old" table not found'),
    ('IJ.renameResults("Results"); print(Table.size("Old"));', '"Old" table not found'),
    ('close("Old"); print(Table.size("Old"));', '"Old" table not found'),
    ('close("Old"); IJ.renameResults("Old", "New");', '"Old" not found'),
    ('Table.create("Results"); close("Results"); IJ.renameResults("Results", "New");',
     '"Results" not found'),
])
def test_stale_names_fail_for_lookup_and_rename(macro, action, message):
    result = macro('Table.create("Old"); Table.set("X", 0, 7);\n' + action + '\nprint("METRIC continued=1");')
    assert result["err"] and "continued" not in result["metrics"], result
    assert message in "\n".join(result["error_reasons"]), result


def test_selection_hooks_are_guarded_and_keyed_by_table_identity(runner):
    # Functions.java:7342,7359,7372 sit after `title = rt.getTitle()` and before the
    # WindowManager lookup; a drifted line would read the wrong locals or none.
    js = runner._DRIVER_JS
    assert '["setSelection", 7342, findWindow +' in js
    assert '["getSelectionStart", 7359, findWindow +' in js
    assert '["getSelectionEnd", 7372, findWindow +' in js
    assert 'if (at != hook[1]) throw new Error("Functions." + hook[0] + " line " + at);' in js
    assert "if (job.fix_table_selection !== false) {" in js
    assert '"tables=functions-getRT-ok,lifecycle-ok" + selectionNote' in js
    # The panel state lives beside the window registry, keyed by the table object.
    assert "public static java.util.IdentityHashMap _headlessPanels = new java.util.IdentityHashMap();" in js
    # TextPanel.setSelection (TextPanel.java:933-941), in IJ1's order.
    clamps = ["if (startLine>endLine) endLine = startLine;", "if (startLine<0) startLine = 0;",
              "if (endLine<0) endLine = 0;", "if (startLine>=rowCount) startLine = rowCount-1;",
              "if (endLine>=rowCount) endLine = rowCount-1;"]
    positions = [js.index(clamp) for clamp in clamps]
    assert positions == sorted(positions)
    # Only (-1, -1) resets (Functions.java:7345-7346); every show resets through
    # setColumnHeadings, and close drops the disposed panel before the slot goes.
    assert "if (from==-1 && to==-1) w._headlessResetSelection();" in js
    assert '"  _headlessShowPanel(name);" +' in js
    close = js[js.index('getDeclaredMethod("close").insertAt(3376,'):js.index("if (closeLine != 3376)")]
    assert close.index("_headlessPanels.remove(r);") < close.index("it.remove();")
    assert 'an.getDeclaredMethod("resetCounter").insertAfter(' in js


_SEL = """
function sel(name, t) {
    print("METRIC " + name + "=" + Table.getSelectionStart(t) + ":" + Table.getSelectionEnd(t));
}
"""


@pytest.mark.fiji_live
def test_set_selection_clamps_reverses_and_resets_like_text_panel(macro):
    result = macro("""
        Table.create("T");
        for (i = 0; i < 5; i++) Table.set("X", i, i);
        Table.update("T");
        sel("fresh", "T");
        Table.setSelection(1, 3, "T"); sel("plain", "T");
        Table.setSelection(3, 1, "T"); sel("reversed", "T");
        Table.setSelection(-4, -2, "T"); sel("negative", "T");
        Table.setSelection(2, 99, "T"); sel("past_end", "T");
        Table.setSelection(7, 9, "T"); sel("beyond", "T");
        Table.setSelection(-1, 3, "T"); sel("half_reset", "T");
        Table.setSelection(1.9, 2.7, "T"); sel("truncated", "T");
        Table.setSelection(-1, -1, "T"); sel("reset", "T");
        Table.setSelection(2, 3);
        print("METRIC front=" + Table.getSelectionStart() + ":" + Table.getSelectionEnd());
    """ + _SEL)
    assert not result["err"], result
    assert result["metrics"] == {
        "fresh": "-1:-1", "plain": "1:3", "reversed": "3:3", "negative": "0:0",
        "past_end": "2:4", "beyond": "4:4", "half_reset": "0:3", "truncated": "1:2",
        "reset": "-1:-1", "front": "2:3",
    }


@pytest.mark.fiji_live
def test_selection_clamps_to_the_rows_the_window_last_showed(macro):
    # Table.set leaves the TextPanel alone until a show (Functions.java:1349), and
    # Table.reset on an open table only resets and raises it (:7426-7429). With no
    # displayed rows TextPanel.setSelection lands both ends on -1 (:937-938).
    result = macro("""
        Table.create("E");
        Table.setSelection(0, 2, "E"); sel("empty", "E");
        Table.set("X", 0, 1); Table.set("X", 1, 2); Table.set("X", 2, 3);
        Table.setSelection(0, 2, "E"); sel("unshown", "E");
        Table.update("E");
        Table.setSelection(0, 2, "E"); sel("shown", "E");
        Table.update("E"); sel("reshown", "E");
        Table.setSelection(1, 2, "E");
        Table.reset("E"); sel("reset_table", "E");
        print("METRIC rows=" + Table.size("E"));
        Table.setSelection(0, 9, "E"); sel("stale_rows", "E");
        Table.update("E");
        sel("cleared", "E");
        Table.setSelection(0, 9, "E"); sel("cleared_set", "E");
    """ + _SEL)
    assert not result["err"], result
    assert result["metrics"] == {
        "empty": "-1:-1", "unshown": "-1:-1", "shown": "0:2", "reshown": "-1:-1",
        "reset_table": "1:2", "rows": "0", "stale_rows": "0:2", "cleared": "-1:-1",
        "cleared_set": "-1:-1",
    }


@pytest.mark.fiji_live
def test_selection_belongs_to_one_window_through_rename_and_close(macro):
    # TextPanel.rename re-shows the rows under the new title (TextPanel.java:673-675),
    # whose setColumnHeadings resets the selection (:145). A closed title reused by a
    # new table starts with none.
    result = macro("""
        Table.create("A");
        for (i = 0; i < 3; i++) Table.set("X", i, i);
        Table.update("A");
        Table.create("B");
        for (i = 0; i < 3; i++) Table.set("X", i, 10 + i);
        Table.update("B");
        Table.setSelection(0, 1, "A");
        Table.setSelection(2, 2, "B");
        sel("a", "A"); sel("b", "B");
        IJ.renameResults("A", "C");
        sel("renamed", "C");
        print("METRIC rows=" + Table.size("C"));
        sel("b_kept", "B");
        Table.setSelection(1, 2, "C");
        close("C");
        Table.create("C");
        for (i = 0; i < 3; i++) Table.set("X", i, 20 + i);
        Table.update("C");
        sel("reused", "C");
        Table.setSelection(1, 1, "C"); sel("reused_set", "C");
        sel("b_still", "B");
    """ + _SEL)
    assert not result["err"], result
    assert result["metrics"] == {
        "a": "0:1", "b": "2:2", "renamed": "-1:-1", "rows": "3", "b_kept": "2:2",
        "reused": "-1:-1", "reused_set": "1:1", "b_still": "2:2",
    }


@pytest.mark.fiji_live
def test_results_window_selection_survives_appends_and_clears_with_the_counter(macro):
    # Measure appends to the Results window (Analyzer.java:864), and so does showing
    # the system table one row longer (ResultsTable.java:1086-1091); Clear Results
    # clears the window with the counter (Analyzer.java:958).
    result = macro("""
        newImage("sample", "8-bit black", 8, 8, 1);
        run("Set Measurements...", "area redirect=None decimal=3");
        run("Measure");
        run("Measure");
        Table.setSelection(0, 9, "Results"); sel("measured", "Results");
        run("Measure"); sel("appended", "Results");
        Table.setSelection(0, 9, "Results"); sel("grown", "Results");
        setResult("Area", nResults, 5);
        updateResults(); sel("updated", "Results");
        Table.setSelection(1, 9, "Results"); sel("one_more", "Results");
        run("Clear Results"); sel("cleared", "Results");
        Table.setSelection(0, 1, "Results"); sel("cleared_set", "Results");
        close();
    """ + _SEL)
    assert not result["err"], result
    assert result["metrics"] == {
        "measured": "0:1", "appended": "0:1", "grown": "0:2", "updated": "0:2",
        "one_more": "1:3", "cleared": "-1:-1", "cleared_set": "-1:-1",
    }


@pytest.mark.fiji_live
def test_selection_start_reads_minus_one_without_a_window_but_end_errors(macro):
    # The system table resolves without a Results window (Functions.java:7630-7631):
    # getSelectionStart falls through to -1 (:7365), getSelectionEnd errors (:7378).
    result = macro("""
        print("METRIC start=" + Table.getSelectionStart("Results"));
        print("METRIC end=" + Table.getSelectionEnd("Results"));
    """)
    assert result["err"] and result["metrics"] == {"start": "-1"}, result
    assert "table not found" in "\n".join(result["error_reasons"]), result


@pytest.mark.fiji_live
@pytest.mark.parametrize("action", [
    'Table.setSelection(0, 1, "Nope");',
    'print(Table.getSelectionStart("Nope"));',
    'print(Table.getSelectionEnd("Nope"));',
    'close("Old"); Table.setSelection(0, 0, "Old");',
    'close("Old"); print(Table.getSelectionStart("Old"));',
])
def test_selection_on_a_missing_table_fails_lookup(macro, action):
    # Functions.getResultsTable errors before the window check (:7632-7633).
    result = macro('Table.create("Old"); Table.set("X", 0, 7); Table.update("Old");\n'
                   + action + '\nprint("METRIC continued=1");')
    assert result["err"] and "continued" not in result["metrics"], result
    title = "Nope" if "Nope" in action else "Old"
    assert f'"{title}" table not found' in "\n".join(result["error_reasons"]), result
