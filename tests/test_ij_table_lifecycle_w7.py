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
