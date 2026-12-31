"""Tests for Milestone M2C: smarter `doctor.py` and headless `debug_macro_session`."""
from __future__ import annotations

import importlib.metadata
import json
import os
import pathlib
import subprocess
import sys

import pytest

from pyfiji.ext import doctor
from pyfiji.ij1 import debugger, executer, interpreter, macro, macro_runner
from pyfiji.ij1.ij import IJ

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _subproc_env() -> dict[str, str]:
    env = os.environ.copy()
    src_str = str(SRC_ROOT)
    existing = env.get("PYTHONPATH", "")
    parts = existing.split(os.pathsep) if existing else []
    if src_str not in parts:
        env["PYTHONPATH"] = f"{src_str}{os.pathsep}{existing}" if existing else src_str
    return env


# ---------------------------------------------------------------------------
# 1. Dynamic-options classification
# ---------------------------------------------------------------------------

def test_doctor_classifies_command_before_dynamic_options():
    src = (
        'run("Median...", "radius=" + r);\n'
        'run("Bio-Formats Importer", "open=" + path);\n'
        'run("TrackMate", "settings=" + cfg);\n'
        'run("No Such Command Anywhere", "a=" + x);\n'
        'run(cmd_var, "sigma=2");\n'
    )
    report = doctor.check_macro_text(src, source="dyn.ijm")
    by_line = {f["line"]: f for f in report["findings"]}

    assert report["ok"] is False

    assert by_line[1]["status"] == "supported"
    assert by_line[1]["target"] == "Median..."
    assert by_line[1]["dynamic_options"] is True
    assert "dynamic" in by_line[1]["message"].lower()

    assert by_line[2]["status"] == "bioformats_plugin"
    assert by_line[2]["dynamic_options"] is True

    assert by_line[3]["status"] == "fiji_jar_plugin"
    assert by_line[3]["dynamic_options"] is True

    assert by_line[4]["status"] == "unrecognized"
    assert by_line[4]["dynamic_options"] is True

    assert by_line[5]["status"] == "dynamic"
    assert by_line[5]["target"] is None


def test_doctor_supported_command_with_dynamic_options_still_makes_ok_false():
    report = doctor.check_macro_text('run("Gaussian Blur...", "sigma=" + s);\n')
    (row,) = report["findings"]
    assert row["status"] == "supported"
    assert row["dynamic_options"] is True
    assert report["ok"] is False


# ---------------------------------------------------------------------------
# 2. IJ.convert legacy aliases, entry points, and ext.install()
# ---------------------------------------------------------------------------

def test_doctor_consults_ij_convert_for_legacy_aliases():
    src = (
        'run("Threshold");\n'
        'run("RGB Split");\n'
        'run("Enhance Contrast", "saturated=0.35");\n'
    )
    report = doctor.check_macro_text(src)
    assert report["ok"] is True
    assert report["counts"] == {"supported": 3}

    rows = report["findings"]
    assert "Make Binary" in rows[0]["message"]
    assert "legacy alias" in rows[0]["message"]
    assert "Split Channels" in rows[1]["message"]
    assert "Enhance Contrast..." in rows[2]["message"]


def test_doctor_recognizes_ext_install_and_entry_point_plugins(monkeypatch, tmp_path):
    cfg = tmp_path / "pyfiji.config"
    cfg.write_text('Plugins>Demo, "Config Entry Tool[K]", demo.Mod\n', encoding="utf-8")

    class _FakePlugIn:
        def run(self, arg=""):
            return None

    class _FakeEP:
        def __init__(self, group, name, value, payload):
            self.group = group
            self.name = name
            self.value = value
            self._payload = payload

        def load(self):
            return self._payload

    eps = [
        _FakeEP(
            "fijera.plugins",
            "dict_ep",
            "pkg.a:ep",
            {"menu": "Plugins", "label": "Dict Entry Tool", "command": _FakePlugIn},
        ),
        _FakeEP(
            "pyfiji.plugins",
            "tuple_ep",
            "pkg.b:ep",
            lambda: [("Plugins", "Tuple Entry Tool", _FakePlugIn)],
        ),
        _FakeEP("fijera.plugins", "cfg_ep", "pkg.c:ep", cfg),
        _FakeEP("fijera.plugins", "cls_ep", "Direct Class Tool", _FakePlugIn),
    ]

    class _FakeEPCollection:
        def select(self, *, group=None):
            return [e for e in eps if e.group == group]

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEPCollection())
    before = dict(executer.COMMANDS)

    src = (
        'run("Auto Threshold", "method=Otsu");\n'
        'run("OME-TIFF...", "save=/tmp/out.ome.tif");\n'
        'run("Dict Entry Tool");\n'
        'run("Tuple Entry Tool");\n'
        'run("Config Entry Tool");\n'
        'run("cls_ep");\n'
    )
    report = doctor.check_macro_text(src)
    assert dict(executer.COMMANDS) == before
    assert report["ok"] is True
    assert report["counts"] == {"supported": 6}


# ---------------------------------------------------------------------------
# 3. eval(...) script engines and Ext.<fn>(...) calls
# ---------------------------------------------------------------------------

def test_doctor_detects_unsupported_script_engines_and_python_eval():
    src = (
        'eval("js", "print(1);");\n'
        'eval("javascript", "x = 1;");\n'
        'eval("bsh", "print(1);");\n'
        'eval("beanshell", "x = 1;");\n'
        'eval("python", "x = 1");\n'
        'eval("1 + 1");\n'
    )
    report = doctor.check_macro_text(src)
    by_line = {f["line"]: f for f in report["findings"]}

    assert report["ok"] is False
    for line in (1, 2, 3, 4):
        assert by_line[line]["kind"] == "eval"
        assert by_line[line]["status"] == "unsupported_script_engine"
        assert "fijera.api" in by_line[line]["message"]
    assert by_line[5]["kind"] == "eval"
    assert by_line[5]["status"] == "supported"
    assert 6 not in by_line
    assert "SCRIPT" in doctor.format_doctor_text(report)


def test_doctor_detects_ext_calls_with_and_without_install():
    no_install = doctor.check_macro_text("Ext.customFunc(1, 2);\n")
    assert no_install["ok"] is False
    assert no_install["findings"][0]["kind"] == "ext"
    assert no_install["findings"][0]["status"] == "unrecognized"
    assert "Ext.install" in no_install["findings"][0]["message"]

    py_ext = doctor.check_macro_text(
        'Ext.install("PythonExtensions");\nExt.customFunc(1, 2);\n'
    )
    assert py_ext["ok"] is True
    assert [f["status"] for f in py_ext["findings"]] == ["supported", "supported"]

    bf_ext = doctor.check_macro_text(
        'Ext.install("Bio-Formats Macro Extensions");\nExt.getSizeX(w);\n'
    )
    assert bf_ext["ok"] is False
    assert [f["status"] for f in bf_ext["findings"]] == [
        "bioformats_plugin", "bioformats_plugin",
    ]

    clij_ext = doctor.check_macro_text(
        'Ext.install("CLIJ2 Macro Extensions");\nExt.CLIJ2_gaussianBlur3D(a, b, 2, 2, 2);\n'
    )
    assert clij_ext["ok"] is False
    assert [f["status"] for f in clij_ext["findings"]] == [
        "fiji_jar_plugin", "fiji_jar_plugin",
    ]
    assert "fijera.api" in clij_ext["findings"][0]["message"]


# ---------------------------------------------------------------------------
# 4. FIJI_PLUGIN_TO_API hints and difflib fuzzy suggestions
# ---------------------------------------------------------------------------

def test_doctor_fiji_plugin_to_api_and_fuzzy_suggestions():
    for plugin in doctor.FIJI_JAR_PLUGINS:
        assert plugin in doctor.FIJI_PLUGIN_TO_API

    report = doctor.check_macro_text(
        'run("StarDist 2D");\n'
        'run("Gaussin Blur...", "sigma=2");\n'
    )
    rows = report["findings"]
    assert rows[0]["status"] == "fiji_jar_plugin"
    assert "segment_nuclei" in rows[0]["message"]

    assert rows[1]["status"] == "unrecognized"
    assert "Did you mean" in rows[1]["message"]
    assert "Gaussian Blur..." in rows[1]["message"]


# ---------------------------------------------------------------------------
# 5. rewrite_bioformats()
# ---------------------------------------------------------------------------

def test_rewrite_bioformats_reports_unsafe_calls_and_only_changes_safe_ones():
    unsafe = 'run("Bio-Formats Importer", "series_2 open=[/a.nd2] split_channels");'
    src = 'run("Bio-Formats Importer", "open=/a.nd2");\n' + unsafe + "\n"
    expected = 'open("/a.nd2");\n' + unsafe + "\n"
    rewritten, changes = doctor.rewrite_bioformats(src)
    assert rewritten == expected
    assert [change["line"] for change in changes] == [1]

    detailed, applied, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (detailed, applied) == (rewritten, changes)
    (skip,) = skipped
    assert skip["line"] == 2
    assert skip["command"] == "Bio-Formats Importer"
    assert skip["original"] == unsafe
    assert skip["unsafe_options"] == ["series_2", "split_channels"]
    assert skip["reason"]


@pytest.mark.parametrize("option", [
    "series_2", "split_channels", "split_timepoints", "split_focal_planes", "specify_range",
    "c_begin_1=1 c_end_1=2", "z_begin=1 z_step=2", "t_end_1=4", "crop", "x_coordinate_1=3",
    "y_coordinate_1=1", "width_1=15", "height_1=22", "open_all_series", "concatenate_series",
    "use_virtual_stack", "virtual", "stitch_tiles", "group_files", "swap_dimensions",
    "display_metadata", "display_ome-xml", "display_rois", "open=/b.nd2", "unknown",
    "color_mode=Other", "view=Other", "stack_order=XYZCT", "autoscale=false",
])
def test_rewrite_bioformats_rejects_unsafe_flags_and_values(option):
    src = f'run("Bio-Formats Importer", "open=/a.nd2 autoscale {option}");'
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (rewritten, changes) == (src, [])
    assert skipped[0]["unsafe_options"] == option.split()


def test_rewrite_bioformats_refuses_a_variable_that_can_hide_series_selection():
    call = 'run("Bio-Formats Importer", "open=" + opts);'
    src = 'opts = "a.nd2 series_2"; ' + call
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (rewritten, changes) == (src, [])
    (skip,) = skipped
    assert skip["original"] == call
    assert skip["reason"] == "unbracketed dynamic open= expression may carry hidden options"


def test_rewrite_bioformats_decodes_macro_escapes_before_checking_options():
    unsafe = r'run("Bio-Formats Importer", "open=/a.nd2\040series_2");'
    safe = r'run("Bio-\106ormats Importer", "open=[/\q\7\77\377\400\a\b\f\n\r\t\v.nd2]");'
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(unsafe + "\n" + safe)
    assert rewritten.startswith(unsafe + "\nopen(")
    assert skipped[0]["unsafe_options"] == ["series_2"]
    assert changes[0]["path"] == "/q\7?\xff 0\a\b\f\n\r\t\v.nd2"


@pytest.mark.parametrize("command", [
    '"Bio-Formats " + "Importer"', '"Bio-" + "Formats Windowless " + "Importer"',
    '"Bio-Formats " + kind', 'prefix + "Bio-Formats Importer"',
])
def test_rewrite_bioformats_reports_computed_importer_commands(command):
    call = f'run({command}, "open=/a.nd2");'
    other = 'run("Bio-Formats " + "Exporter", "save=/out.tif");'
    src = other + "\n" + call
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (rewritten, changes) == (src, [])
    assert [s["original"] for s in skipped] == [call]
    assert skipped[0]["line"] == 2
    assert "command" in skipped[0]["reason"]


@pytest.mark.parametrize("options", [
    '"open="', '"open=[]"', '"open=[/a.nd2"', '"open=[/a.nd2]series_2"',
    '"open=[" + p', '"open=" + path + " series_" + n',
    '"series_2 open=[" + p + "]"', '"open=[" + p + "] " + opts',
    '"open=[" + p + "]" + opts', '"open=" + p + " open=" + q',
    '"open=/a.nd2 " + "split_channels"', '"open=/a.nd2" + opts',
    'prefix + "open=" + p', 'opts', '"open=" + (p + " series_2")', '"open=" + p + opts',
    '"open=" + dir + opts', '"open=" + folder + file + " quiet"',
    '"open=" + getDirectory("home") + file', '"open=" + dir + "/" + opts',
    '"open=" + dir + opts + "tail"', '"open=/data/" + opts',
    '"open=" + getOptions()', '"open=" + p +', '"open=[" + p + "]" + " crop"',
])
def test_rewrite_bioformats_refuses_malformed_or_opaque_options(options):
    src = f'run("Bio-Formats Windowless Importer", {options});'
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (rewritten, changes) == (src, [])
    assert skipped[0]["original"] == src
    assert skipped[0]["reason"]


def test_rewrite_bioformats_reports_incomplete_calls_and_keeps_nested_source_intact():
    nested = 'run("Bio-Formats Importer", run("Bio-Formats Importer", "open=/a.nd2"));'
    incomplete = 'run("Bio-Formats Importer", "open=/a.nd2 series_2"'
    src = nested + "\n" + incomplete
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert (rewritten, changes) == (src, [])
    assert [s["original"] for s in skipped] == [nested, incomplete]


def test_rewrite_bioformats_accepts_only_complete_safe_options_around_the_path():
    src = (
        'run("Bio-Formats Importer", "quiet open=[/a series_2.nd2] view=Standard ImageJ '
        'stack_order=Default roimanager");\n'
        'run("Bio-Formats Importer", "open=\'/a b.nd2\' windowless color_mode=Composite '
        'stack_order=XYCZT");\n'
        'run("Bio-Formats Importer", "open=[" + p + "] " + "autoscale");'
    )
    rewritten, changes, skipped = doctor.rewrite_bioformats_detailed(src)
    assert rewritten == 'open("/a series_2.nd2");\nopen("/a b.nd2");\nopen(p);'
    assert len(changes) == 3
    assert not skipped


def test_rewrite_bioformats_rewrites_literals_and_preserves_comments():
    src = (
        '// run("Bio-Formats Importer", "open=/ignored/comment.nd2");\n'
        '/* run("Bio-Formats Importer", "open=/ignored/block.nd2"); */\n'
        'note = "run(\\"Bio-Formats Importer\\", \\"open=/ignored/str.nd2\\")";\n'
        '    run("Bio-Formats Importer", "open=/data/cell.nd2 autoscale color_mode=Default");\n'
        'run("Bio-Formats Windowless Importer", "open=[/data/my stack.czi] view=Hyperstack");\n'
        'run("Bio-Formats Importer", "open=C:\\\\data\\\\win.nd2 autoscale");\n'
        'run("Bio-Formats Importer", "open=[" + dynPath + "]");\n'
        'run("Bio-Formats Importer", opaqueOpts);\n'
        'run("Gaussian Blur...", "sigma=2");\n'
    )
    rewritten, changes = doctor.rewrite_bioformats(src)

    assert len(changes) == 4
    assert [c["line"] for c in changes] == [4, 5, 6, 7]
    assert changes[0]["path"] == "/data/cell.nd2"
    assert changes[1]["path"] == "/data/my stack.czi"
    assert changes[2]["path"] == r"C:\data\win.nd2"
    assert changes[3]["path"] == "dynPath"
    assert changes[3]["dynamic"] is True

    lines = rewritten.splitlines()
    assert lines[0].startswith("// run(")
    assert lines[1].startswith("/* run(")
    assert lines[2].startswith('note = "')
    assert lines[3] == '    open("/data/cell.nd2");'
    assert lines[4] == 'open("/data/my stack.czi");'
    assert lines[5] == r'open("C:\\data\\win.nd2");'
    assert lines[6] == "open(dynPath);"
    assert lines[7] == 'run("Bio-Formats Importer", opaqueOpts);'
    assert lines[8] == 'run("Gaussian Blur...", "sigma=2");'

    # Rewritten result is clean for the two POSIX paths (Windows path checks .nd2 extra).
    post = doctor.check_macro_text('open("/data/cell.nd2");\n')
    assert post["findings"][0]["kind"] == "open"
    assert post["findings"][0]["extension"] == ".nd2"


# ---------------------------------------------------------------------------
# 6. debug_macro_session() & MacroDebugger enhancements
# ---------------------------------------------------------------------------

def test_debug_macro_session_trace_watch_and_json_output():
    IJ.logs.clear()
    code = (
        "x = 10;\n"
        "y = x * 2;\n"
        "arr = newArray(1, 2, 3);\n"
        "print(y);\n"
    )
    res = doctor.debug_macro_session(
        code,
        mode="trace",
        watch=["x", "y + 5", "lengthOf(arr)"],
    )
    assert res["ok"] is True
    assert res["error"] is None
    assert res["lines_visited"] == [1, 2, 3, 4]
    assert res["logs"] == ["20"]

    # Watch evaluation tracks values as variables come into scope.
    ev1, ev2, ev3, ev4 = res["events"]
    assert "error" in ev1["watches"]["x"]
    assert ev2["watches"]["x"] == 10.0
    assert ev3["watches"]["y + 5"] == 25.0
    assert ev4["watches"]["lengthOf(arr)"] == 3

    final_map = {v["name"]: v["value"] for v in res["final_variables"]}
    assert final_map["x"] == 10.0
    assert final_map["y"] == 20.0
    assert final_map["arr"] == [1.0, 2.0, 3.0]

    # Entire payload is JSON-serializable without custom encoders.
    encoded = json.dumps(res)
    decoded = json.loads(encoded)
    assert decoded["lines_visited"] == [1, 2, 3, 4]


def test_debug_macro_session_breakpoints_and_commands():
    code = (
        "a = 1;\n"
        "a = 2;\n"
        "a = 3;\n"
        "a = 4;\n"
        "return '' + a;\n"
    )
    res = doctor.debug_macro_session(
        code,
        mode="run",
        breakpoints=[2, 4],
        commands=["run", "run"],
    )
    assert res["ok"] is True
    assert res["return_value"] == "4"
    assert res["lines_visited"] == [2, 4]
    assert all(ev["breakpoint"] is True for ev in res["events"])
    assert res["events"][0]["variables"][0]["value"] == 1.0
    assert res["events"][1]["variables"][0]["value"] == 3.0


def test_debug_macro_session_max_steps_file_include_and_errors(tmp_path):
    # Infinite loop bounded cleanly by max_steps
    loop_res = doctor.debug_macro_session(
        "i = 0;\nwhile (true) {\n  i = i + 1;\n}\n",
        mode="trace",
        max_steps=4,
    )
    assert loop_res["ok"] is False
    assert "max_steps=4" in (loop_res["error"] or "")
    assert len(loop_res["events"]) == 4

    # .ijm file with #include and getArgument()
    inc = tmp_path / "helper.ijm"
    inc.write_text("function doubleIt(v) { return v * 2; }\n", encoding="utf-8")
    main_ijm = tmp_path / "run_me.ijm"
    main_ijm.write_text(
        '#include "helper.ijm"\n'
        'arg = getArgument();\n'
        'val = doubleIt(7);\n'
        'print(arg + ":" + val);\n',
        encoding="utf-8",
    )
    prev_batch = macro.batch_mode
    prev_fp = macro_runner.Macro_Runner.file_path
    file_res = doctor.debug_macro_session(main_ijm, arg="ok", mode="trace")
    assert file_res["ok"] is True
    assert file_res["logs"] == ["ok:14"]
    assert macro.batch_mode is prev_batch
    assert macro_runner.Macro_Runner.file_path == prev_fp
    assert interpreter.Interpreter.instance is None

    # Macro error captured cleanly without leaking state
    err_res = doctor.debug_macro_session("x = unknown_var + 1;\n", mode="trace")
    assert err_res["ok"] is False
    assert err_res["error"] is not None
    assert interpreter.Interpreter.instance is None

    with pytest.raises(ValueError, match="Unknown debug mode"):
        doctor.debug_macro_session("x = 1;\n", mode="bogus")
    with pytest.raises(FileNotFoundError):
        doctor.debug_macro_session(tmp_path / "missing.ijm")


def test_macro_debugger_watch_and_get_state_unit():
    dbg = debugger.MacroDebugger(mode=debugger.TRACE, breakpoints=[2], watch=["x", "x + 1"])
    interp = interpreter.Interpreter()
    interp.set_debugger(dbg)
    interp.set_debug_mode(debugger.TRACE)
    interp.run("x = 3;\ny = x + 4;\n")

    state = dbg.get_state(interp)
    assert state["breakpoints"] == [2]
    assert state["steps"] == 2
    assert {v["name"]: v["value"] for v in state["variables"]} == {"x": 3.0, "y": 7.0}
    assert dbg.evaluate_watch("x * y", interp) == {"expression": "x * y", "value": 21.0, "ok": True}


# ---------------------------------------------------------------------------
# 7. Zero-Qt subprocess invariant
# ---------------------------------------------------------------------------

def test_doctor_and_debug_macro_session_never_import_pyside6():
    probe = (
        "import sys\n"
        "from pyfiji.ext import doctor\n"
        "doctor.check_macro_text('run(\"Threshold\"); eval(\"js\", \"1\"); Ext.foo();')\n"
        "doctor.rewrite_bioformats('run(\"Bio-Formats Importer\", \"open=/a.nd2\");')\n"
        "res = doctor.debug_macro_session('a = 1; b = a + 2;', mode='trace', watch=['a'])\n"
        "assert res['ok'] is True\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_subproc_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
