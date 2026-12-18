"""Tests for Batch 37 (B37-2): MacroDebugger, FunctionFinder, #include, and JAR: runner.

Headless-safe: no desktop windows are shown (`Editor` is never `.show()`n) and
`outside.PERFORM` is isolated by `tests/conftest.py`.
"""
from __future__ import annotations

import zipfile

import pytest

from pyfiji.ij1 import (
    debugger,
    editor,
    function_finder,
    functions as fn_mod,
    macro_constants as mc,
    menus,
    outside,
    program,
)
from pyfiji.ij1.debugger import (
    FAST_TRACE,
    NOT_DEBUGGING,
    RUN_TO_CARET,
    RUN_TO_COMPLETION,
    RUN_TO_EXPRESSION,
    STEP,
    TRACE,
    MacroDebugger,
)
from pyfiji.ij1.function_finder import build_function_catalog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.editor import Editor


@pytest.fixture(autouse=True)
def _isolate_b37(app):
    saved_ff_listener = function_finder.show_listener
    saved_ed_listener = editor.show_listener
    saved_file_path = Macro_Runner.file_path
    saved_plugins = menus.plugins_path()
    saved_macros = menus.macros_path()
    saved_handoffs = list(outside.HANDOFFS)

    WindowManager.reset()
    editor.reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.last_error_message = None
    outside.HANDOFFS.clear()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        function_finder.show_listener = saved_ff_listener
        editor.show_listener = saved_ed_listener
        Macro_Runner.file_path = saved_file_path
        menus._plugins_path = saved_plugins
        menus._macros_path = saved_macros
        outside.HANDOFFS[:] = saved_handoffs
        WindowManager.reset()
        editor.reset()
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.last_error_message = None
        program.reset_system_table()


# ---------------------------------------------------------------------------
# 1. Debugger constants & Interpreter wiring
# ---------------------------------------------------------------------------

def test_debugger_constants_match_spec():
    assert NOT_DEBUGGING == 0
    assert STEP == 1
    assert TRACE == 2
    assert FAST_TRACE == 3
    assert RUN_TO_COMPLETION == 4
    assert RUN_TO_EXPRESSION == 5
    assert RUN_TO_CARET == 6
    assert debugger.NOT_DEBUGGING == MacroDebugger.NOT_DEBUGGING == 0
    assert debugger.RUN_TO_CARET == MacroDebugger.RUN_TO_CARET == 6


def test_interpreter_debugger_accessors_and_zero_overhead_when_disabled():
    interp = Interpreter()
    assert interp.debug_mode == NOT_DEBUGGING
    assert interp.get_debug_mode() == NOT_DEBUGGING
    assert interp.debugger is None
    assert interp.get_debugger() is None

    calls = []

    class _SpyDebugger:
        def debug(self, i, mode):
            calls.append((i.get_line_number(), mode))
            return 0

    spy = _SpyDebugger()
    # Explicitly attach debugger with mode forced to NOT_DEBUGGING (0):
    interp.debugger = spy
    interp.set_debug_mode(NOT_DEBUGGING)
    interp.run("x = 1;\ny = 2;\n")
    assert calls == []

    # set_debugger(spy) enables STEP when debug_mode was 0; set_debugger(None) clears it.
    interp2 = Interpreter()
    interp2.set_debugger(spy)
    assert interp2.get_debugger() is spy
    assert interp2.get_debug_mode() == STEP
    interp2.set_debugger(None)
    assert interp2.get_debugger() is None
    assert interp2.get_debug_mode() == NOT_DEBUGGING


# ---------------------------------------------------------------------------
# 2. MacroDebugger modes, variables, breakpoints, generators, abort
# ---------------------------------------------------------------------------

def test_macro_debugger_step_and_variable_inspection():
    snapshots = []

    def on_step(dbg, interp, mode):
        snapshots.append((
            interp.get_line_number(),
            mode,
            {v["name"]: (v["value"], v["type"]) for v in dbg.get_variables(interp)},
        ))

    dbg = MacroDebugger(step_callback=on_step)
    interp = Interpreter()
    interp.set_debugger(dbg)
    interp.set_debug_mode(STEP)
    interp.run(
        'a = 10;\n'
        'b = "hello";\n'
        'c = newArray(1, 2, 3);\n'
        'd = a + 5;\n'
    )
    assert len(snapshots) == 4
    assert [line for line, _, _ in snapshots] == [1, 2, 3, 4]
    # Before line 2 executes, `a` is already bound; before line 4 executes, `a`, `b`, `c` are bound.
    last_vars = snapshots[-1][2]
    assert last_vars["a"] == (10.0, "number")
    assert last_vars["b"] == ("hello", "string")
    assert last_vars["c"] == ([1.0, 2.0, 3.0], "array")
    # After run completes, final variable `d` is also inspectable on interp.
    final_vars = {v["name"]: v for v in dbg.get_variables(interp)}
    assert final_vars["d"]["value"] == 15.0
    assert final_vars["d"]["type"] == "number"


def test_macro_debugger_trace_fast_trace_and_run_to_completion():
    code = "x = 1;\nx = 2;\nx = 3;\nprint(x);\n"

    dbg_trace = MacroDebugger(mode=TRACE)
    interp = Interpreter()
    interp.set_debugger(dbg_trace)
    interp.set_debug_mode(TRACE)
    interp.run(code)
    assert dbg_trace.lines_visited == [1, 2, 3, 4]
    assert IJ.logs == ["3"]

    IJ.logs.clear()
    dbg_fast = MacroDebugger(mode=FAST_TRACE)
    interp2 = Interpreter()
    interp2.set_debugger(dbg_fast)
    interp2.set_debug_mode(FAST_TRACE)
    interp2.run(code)
    assert dbg_fast.lines_visited == [1, 2, 3, 4]
    assert IJ.logs == ["3"]

    IJ.logs.clear()
    dbg_run = MacroDebugger(mode=RUN_TO_COMPLETION)
    interp3 = Interpreter()
    interp3.set_debugger(dbg_run)
    interp3.set_debug_mode(RUN_TO_COMPLETION)
    interp3.run(code)
    assert dbg_run.lines_visited == []
    assert IJ.logs == ["3"]


def test_macro_debugger_run_to_caret_run_to_expression_and_breakpoints():
    code = (
        "x = 1;\n"
        "x = 2;\n"
        "x = 3;\n"
        "x = 4;\n"
        "print(x);\n"
    )

    # RUN_TO_CARET: skips lines 1-2, pauses at line 3 and switches to STEP for 4, 5.
    dbg_caret = MacroDebugger()
    dbg_caret.run_to_caret(3)
    interp = Interpreter()
    interp.set_debugger(dbg_caret)
    interp.set_debug_mode(RUN_TO_CARET)
    interp.run(code)
    assert dbg_caret.lines_visited == [3, 4, 5]

    # RUN_TO_EXPRESSION: pauses once x == 3 is true (line 4 before x=4), then steps.
    dbg_expr = MacroDebugger()
    dbg_expr.run_to_expression("x == 3")
    interp2 = Interpreter()
    interp2.set_debugger(dbg_expr)
    interp2.set_debug_mode(RUN_TO_EXPRESSION)
    interp2.run(code)
    assert dbg_expr.lines_visited == [4, 5]

    # Breakpoints during RUN_TO_COMPLETION:
    dbg_bp = MacroDebugger(mode=RUN_TO_COMPLETION)
    assert dbg_bp.toggle_breakpoint(2) is True
    assert dbg_bp.has_breakpoint(2) is True
    assert dbg_bp.toggle_breakpoint(2) is False
    assert dbg_bp.has_breakpoint(2) is False
    dbg_bp.set_breakpoints([2, 4])
    assert dbg_bp.get_breakpoints() == [2, 4]
    # On line 2 breakpoint, switch back to RUN_TO_COMPLETION so line 3 is skipped and line 4 hits!
    dbg_bp._commands = iter([RUN_TO_COMPLETION, RUN_TO_COMPLETION])
    interp3 = Interpreter()
    interp3.set_debugger(dbg_bp)
    interp3.set_debug_mode(RUN_TO_COMPLETION)
    interp3.run(code)
    assert dbg_bp.lines_visited == [2, 4]


def test_macro_debugger_generator_and_abort():
    seen = []

    def driver():
        ev = yield
        seen.append((ev["line"], {v["name"]: v["value"] for v in ev["variables"]}))
        ev2 = yield STEP
        seen.append((ev2["line"], {v["name"]: v["value"] for v in ev2["variables"]}))
        yield "abort"

    dbg = MacroDebugger(step_generator=driver())
    interp = Interpreter()
    interp.set_debugger(dbg)
    interp.set_debug_mode(STEP)
    interp.run(
        'x = 1;\n'
        'x = 2;\n'
        'print("should_not_run");\n'
    )
    assert [ln for ln, _ in seen] == [1, 2]
    assert dbg.aborted is True
    assert dbg.finished is True
    assert interp.is_done() is True
    assert IJ.logs == []


# ---------------------------------------------------------------------------
# 3. FunctionFinder catalog, filtering, open_description, insert, seam
# ---------------------------------------------------------------------------

def test_function_finder_catalog_and_namespaces():
    catalog = build_function_catalog()
    names = {entry.name for entry in catalog}

    # Core macro_constants categories
    for fn_name, _ in mc.PREDEFINED_FUNCTIONS:
        assert fn_name in names
    for fn_name, _ in mc.NUMERIC_FUNCTIONS:
        assert fn_name in names
    for fn_name, _ in mc.STRING_FUNCTIONS:
        assert fn_name in names
    for fn_name, _ in mc.ARRAY_FUNCTIONS:
        assert fn_name in names
    for fn_name, _ in mc.VARIABLE_FUNCTIONS:
        assert fn_name in names

    # All 15 required namespaces
    required_namespaces = (
        "Overlay", "Roi", "RoiManager", "Plot", "Fit", "File", "Table",
        "Dialog", "Stack", "String", "IJ", "Array", "Property", "List", "Ext",
    )
    for ns in required_namespaces:
        assert any(e.namespace == ns for e in catalog), f"Missing namespace {ns}"

    # BUILT_IDS annotation + built_only filter
    sin_entry = next(e for e in catalog if e.name == "sin")
    assert sin_entry.built is True
    assert sin_entry.function_id == mc.SIN
    assert mc.SIN in fn_mod.BUILT_IDS

    # batch 2026-12-09 W1-W3: W2-1 transcribed `Plot.makeHighResolution`
    # (`Plot.java:1261` -> `ij1/plot.py:3440`), so it left
    # `function_finder._PLOT_MEMBERS_ABSENT` and the catalog now calls it built.
    make_hr = next(e for e in catalog if e.name == "Plot.makeHighResolution")
    assert make_hr.built is True

    built_only = build_function_catalog(built_only=True)
    assert all(e.built for e in built_only)
    assert any(e.name == "Plot.makeHighResolution" for e in built_only)


def test_function_finder_filter_open_description_insert_and_seam(app, monkeypatch):
    import sys

    opened = []
    function_finder.show_listener = lambda ff: opened.append(ff)

    ed = Editor(options=editor.get_options("sample.ijm"))
    ed.create("sample.ijm", "x = ;\n")
    cursor = ed.ta.textCursor()
    cursor.setPosition(4)
    ed.ta.setTextCursor(cursor)

    finder = ed.show_macro_functions()
    assert opened == [finder]
    assert finder.editor is ed

    matches = finder.filter_functions("overlay.add")
    assert any(e.name == "Overlay.addSelection" for e in matches)
    assert all("overlay.add" in e.name.lower() for e in matches)

    monkeypatch.setattr(sys, "platform", "win32")
    url = finder.open_description("Overlay.addSelection(color)")
    assert url.endswith("/functions.html#Overlay.addSelection")
    assert len(outside.HANDOFFS) == 1
    assert url in " ".join(outside.HANDOFFS[0].argv)

    inserted = finder.insert_selection(ed, "sin(1.5)")
    assert inserted == "sin(1.5)"
    assert ed.get_text() == "x = sin(1.5);\n"

    ed.close()
    assert finder.closed is True


# ---------------------------------------------------------------------------
# 4. Editor.do_include, ui.editor wiring, and NOT_TRANSCRIBED retirement
# ---------------------------------------------------------------------------

def test_editor_not_transcribed_retired_functions_kept_javascript():
    assert "functions" not in editor.NOT_TRANSCRIBED
    assert "javascript" in editor.NOT_TRANSCRIBED


def test_do_include_quotes_angles_macros_dir_recursion_and_cycle_guard(tmp_path):
    base_dir = tmp_path / "work"
    macros_dir = tmp_path / "macros"
    base_dir.mkdir()
    macros_dir.mkdir()
    menus._macros_path = str(macros_dir) + "/"

    (base_dir / "leaf.ijm").write_text("function leaf_val() { return 40; }\n", encoding="utf-8")
    (base_dir / "mid.ijm").write_text(
        '#include "leaf.ijm"\nfunction mid_val() { return leaf_val() + 2; }\n',
        encoding="utf-8",
    )
    (macros_dir / "global_helper.ijm").write_text(
        "function greet() { return \"ok\"; }\n",
        encoding="utf-8",
    )

    main_src = '#include "mid.ijm"\n#include <global_helper.ijm>\nprint(mid_val());\nprint(greet());\n'
    expanded = Editor.do_include(main_src, base_dir=str(base_dir))
    assert "#include" not in expanded
    assert expanded.startswith("//\n//\nprint(mid_val());\n")

    Macro_Runner().run_macro(expanded, "")
    assert IJ.logs == ["42", "ok"]

    # Cycle guard: a -> b -> a
    (base_dir / "cyc_a.ijm").write_text('#include "cyc_b.ijm"\n', encoding="utf-8")
    (base_dir / "cyc_b.ijm").write_text('#include "cyc_a.ijm"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="Circular #include"):
        editor.do_include('#include "cyc_a.ijm"\n', base_dir=str(base_dir))
    assert IJ.last_error_message is not None and "Circular #include" in IJ.last_error_message

    # Missing include file
    with pytest.raises(FileNotFoundError):
        editor.do_include('#include "missing.ijm"\n', base_dir=str(base_dir))


def test_ui_editor_run_macro_text_with_debug_and_include(tmp_path, app):
    (tmp_path / "inc.ijm").write_text("function inc(v) { return v + 10; }\n", encoding="utf-8")
    main_file = tmp_path / "dbg_demo.ijm"
    main_file.write_text('#include "inc.ijm"\na = inc(5);\nprint(a);\n', encoding="utf-8")

    ed = Editor(options=editor.get_options("dbg_demo.ijm"))
    ed.open(str(tmp_path) + "/", "dbg_demo.ijm")

    steps = []
    dbg = MacroDebugger(
        ed,
        mode=STEP,
        step_callback=lambda d, interp, mode: steps.append(
            (
                interp.get_line_number(),
                {v["name"]: v["value"] for v in d.get_variables(interp)},
                ed.ta.textCursor().selectedText(),
            )
        ),
    )
    ed.run_macro_text(debug=True, debugger=dbg)
    assert dbg.finished is True
    assert IJ.logs == ["15"]
    assert [ln for ln, _, _ in steps] == [2, 4, 3]
    assert steps[0][2] == "a = inc(5);"
    assert steps[2][2] == "print(a);"
    # Line 4 is inside the included function `inc(v)` with parameter v = 5.0
    assert steps[1][1]["v"] == 5.0
    # At line 3, `a` is already 15.0 in the variable table
    assert steps[2][1]["a"] == 15.0
    assert ed.ta.textCursor().hasSelection() is False

    # Non-debug run_macro_text also resolves #include
    IJ.logs.clear()
    ed.run_macro_text(debug=False)
    assert IJ.logs == ["15"]


# ---------------------------------------------------------------------------
# 5. Macro_Runner.run_macro_from_jar & run_macro_file doInclude
# ---------------------------------------------------------------------------

def test_macro_runner_jar_lookups_and_file_include(tmp_path):
    plugins_dir = tmp_path / "plugins"
    sub_dir = plugins_dir / "MyPkg"
    macros_dir = tmp_path / "macros"
    sub_dir.mkdir(parents=True)
    macros_dir.mkdir()
    menus._plugins_path = str(plugins_dir) + "/"
    menus._macros_path = str(macros_dir) + "/"

    (macros_dir / "jar_inc.ijm").write_text("function mul2(x) { return x * 2; }\n", encoding="utf-8")

    jar_a = sub_dir / "demo_plugin.jar"
    with zipfile.ZipFile(jar_a, "w") as zf:
        zf.writestr("Demo_Macro.ijm", 'print("from_jar:" + getArgument());\n')
        zf.writestr("macros/Included_Jar.ijm", '#include "jar_inc.ijm"\nprint(mul2(21));\n')

    jar_b = tmp_path / "standalone.jar"
    with zipfile.ZipFile(jar_b, "w") as zf:
        zf.writestr("sub/Explicit.ijm", 'return "explicit:" + getArgument();\n')

    # Bare name lookup across plugins/ subdirectories
    Macro_Runner().run_macro_from_jar("Demo_Macro.ijm", "abc")
    assert IJ.logs == ["from_jar:abc"]

    # Macro_Runner.run("JAR:...") retires NotTranscribed
    IJ.logs.clear()
    Macro_Runner().run("JAR:Included_Jar.ijm")
    assert IJ.logs == ["42"]

    # Explicit jar_path!resource syntax
    ret = Macro_Runner.run_macro_from_jar(f"{jar_b}!sub/Explicit.ijm", "xyz")
    assert ret == "explicit:xyz"

    # Missing JAR resource reports IJ.error and returns None
    IJ.last_error_message = None
    assert Macro_Runner.run_macro_from_jar("NoSuchResource.ijm", "") is None
    assert IJ.last_error_message is not None and "NoSuchResource.ijm" in IJ.last_error_message

    # run_macro_file resolves #include and preserves .js/.bsh SCRIPT_ENGINES refusal
    IJ.logs.clear()
    caller = tmp_path / "caller.ijm"
    caller.write_text('#include "jar_inc.ijm"\nprint(mul2(7));\n', encoding="utf-8")
    Macro_Runner().run_macro_file(str(caller), "")
    assert IJ.logs == ["14"]

    js_file = tmp_path / "script.js"
    js_file.write_text("print(1);\n", encoding="utf-8")
    with pytest.raises(NotTranscribed):
        Macro_Runner().run_macro_file(str(js_file), "")

    bsh_file = tmp_path / "script.bsh"
    bsh_file.write_text("print(1);\n", encoding="utf-8")
    with pytest.raises(NotTranscribed):
        Macro_Runner().run_macro_file(str(bsh_file), "")
