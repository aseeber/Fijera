"""Pure-offline, zero-Qt degenerate-input & analytical suite for ``pyfiji.ext.plugin_scaffold``."""
from __future__ import annotations

import subprocess
import sys

import pytest

from pyfiji.ext import entry_points, plugin_scaffold
from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

pytestmark = pytest.mark.filterwarnings("error::RuntimeWarning")


class _FakeEP:
    def __init__(
        self,
        name: str,
        payload,
        *,
        group: str = entry_points.FIJERA_GROUP,
        value: str = "pkg:fn",
    ) -> None:
        self.name = name
        self.group = group
        self.value = value
        self._payload = payload

    def load(self):
        if isinstance(self._payload, BaseException):
            raise self._payload
        return self._payload


@pytest.fixture(autouse=True)
def _clean_state(tmp_path):
    saved_commands = dict(executer.COMMANDS)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    IJ.logs.clear()
    try:
        yield
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        WindowManager.reset()
        IJ.logs.clear()


# ---------------------------------------------------------------- zero-Qt
def test_zero_qt_subprocess(tmp_path):
    code = (
        "import pathlib, sys\n"
        "from pyfiji.ext import plugin_scaffold\n"
        f"tmp = pathlib.Path({str(tmp_path)!r})\n"
        "pdir = tmp / 'plugins'\n"
        "pdir.mkdir()\n"
        "plugin_scaffold.init_plugin('sub_tool', parent_dir=pdir)\n"
        "rep = plugin_scaffold.check_plugins(ijpath=tmp, entry_points_provider=[])\n"
        "assert rep['ok'] is True\n"
        "assert 'Status: OK' in plugin_scaffold.format_plugin_check_report(rep)\n"
        "bad = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.') "
        "or m == 'shiboken6' or m.startswith('shiboken6.') "
        "or m == 'pyfiji.ui' or m.startswith('pyfiji.ui.')]\n"
        "assert not bad, bad\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, check=False
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ----------------------------------------------------- check_plugins degenerate
def test_check_plugins_ijpath_edge_cases(tmp_path):
    missing = tmp_path / "no_such_dir"
    rep_missing = plugin_scaffold.check_plugins(ijpath=missing, entry_points_provider=[])
    assert rep_missing["ok"] is True
    assert rep_missing["plugins_dir"] is None
    assert any("does not exist" in w for w in rep_missing["warnings"])

    empty_ij = tmp_path / "empty_ij"
    empty_ij.mkdir()
    rep_no_p = plugin_scaffold.check_plugins(ijpath=empty_ij, entry_points_provider=[])
    assert rep_no_p["ok"] is True and rep_no_p["plugins_dir"] is None

    # ijpath pointing directly to plugins/ directory
    pdir = tmp_path / "plugins"
    pdir.mkdir()
    plugin_scaffold.init_plugin("direct_plug", parent_dir=pdir)
    rep_direct = plugin_scaffold.check_plugins(ijpath=pdir, entry_points_provider=[])
    assert rep_direct["ok"] is True and rep_direct["plugins_dir"] == str(pdir)


def test_check_plugins_invalid_utf8_and_config_grammar(tmp_path):
    pdir = tmp_path / "plugins"
    bad_utf8 = pdir / "bad_utf8"
    bad_utf8.mkdir(parents=True)
    (bad_utf8 / "pyfiji.config").write_bytes(b"\xff\xfe\xfd")

    grammar_bad = pdir / "grammar_bad"
    grammar_bad.mkdir(parents=True)
    (grammar_bad / "mod.py").write_text("class Cmd:\n    def run(self, a=''): pass\n", encoding="utf-8")
    (grammar_bad / "pyfiji.config").write_text(
        "\n".join(
            [
                "NoQuoteHere",
                'Plugins>Sub junk "Cmd", mod.Cmd',
                'Plugins junk "Cmd", mod.Cmd',
                ', "EmptyPrefix", mod.Cmd',
                'Plugins>Sub, "Unterminated',
                'Plugins>Sub, "-", trailing_junk',
                'Plugins>Sub, "", mod.Cmd',
                'Plugins>Sub, "NoCommaAfterLabel" mod.Cmd',
                'Plugins>Sub, "MissingTarget", ',
                'Plugins>Sub, "BadArg", mod.Cmd("unterminated',
                'Plugins>Sub, "BadDotted", bad..mod.Cmd',
                'Plugins>Sub, "BadIdent", 123.Cmd',
                'Help>About MyPlugin, "ValidAbout[A]", mod.Cmd',
            ]
        ),
        encoding="utf-8",
        newline="\n",
    )

    rep = plugin_scaffold.check_plugins(ijpath=tmp_path, entry_points_provider=[])
    assert rep["ok"] is False
    by_name = {d["name"]: d for d in rep["directory_plugins"]}
    assert by_name["bad_utf8"]["ok"] is False
    assert "Failed to read" in by_name["bad_utf8"]["errors"][0]

    gb = by_name["grammar_bad"]
    assert gb["ok"] is False
    assert len(gb["errors"]) == 12
    assert len(gb["commands"]) == 1
    assert gb["commands"][0]["menu"] == "Help>About Plugins"
    assert gb["commands"][0]["label"] == "ValidAbout"

    # Temporary package prefixes must always be cleaned up from sys.modules
    assert not any(
        k.startswith((plugin_scaffold._CHECK_DIR_PACKAGE, plugin_scaffold._CHECK_EP_PACKAGE))
        for k in sys.modules
    )


def test_check_plugins_entry_point_degenerate_payloads(tmp_path):
    # Factory recursion > depth 3
    def f4():
        return lambda: lambda: lambda: {"menu": "Plugins", "label": "Deep", "command": lambda: None}
    missing_path = tmp_path / "does_not_exist"
    no_cfg_dir = tmp_path / "no_cfg_dir"
    no_cfg_dir.mkdir()

    eps = [
        _FakeEP("", {"menu": "Plugins", "label": "EmptyEpName", "command": lambda: None}),
        _FakeEP("rec4", f4),
        _FakeEP("bad_desc_type", [123]),
        _FakeEP("empty_lbl", {"menu": "Plugins", "label": "", "command": lambda: None}),
        _FakeEP("ws_lbl", {"menu": "Plugins", "label": "   ", "command": lambda: None}),
        _FakeEP("ws_shortcut_lbl", {"menu": "Plugins", "label": " [X]", "command": lambda: None}),
        _FakeEP("not_invokable", {"menu": "Plugins", "label": "NumCmd", "command": 42}),
        _FakeEP("bad_str_attr", {"menu": "Plugins", "label": "BadAttr", "command": "pyfiji.ext.plugin_scaffold.NO_SUCH"}),
        _FakeEP("str_non_inv", {"menu": "Plugins", "label": "NonInvStr", "command": "pyfiji.ext.plugin_scaffold._CHECK_DIR_PACKAGE"}),
        _FakeEP("path_missing", missing_path),
        _FakeEP("path_no_cfg", no_cfg_dir),
        _FakeEP("bad_str_cfg", "bad config line"),
        _FakeEP("empty_list", []),
        _FakeEP("sep_only", [{"menu": "Plugins", "label": "-", "command": lambda: None}]),
    ]

    rep = plugin_scaffold.check_plugins(ijpath=tmp_path, entry_points_provider=eps)
    assert rep["ok"] is False
    by_ep = {item["name"]: item for item in rep["entry_points"]}
    for failing in (
        "",
        "rec4",
        "bad_desc_type",
        "empty_lbl",
        "ws_lbl",
        "ws_shortcut_lbl",
        "not_invokable",
        "bad_str_attr",
        "str_non_inv",
        "path_missing",
        "path_no_cfg",
        "bad_str_cfg",
    ):
        assert by_ep[failing]["ok"] is False, failing
    assert by_ep["empty_list"]["ok"] is True and by_ep["empty_list"]["warnings"]
    assert by_ep["sep_only"]["ok"] is True and by_ep["sep_only"]["commands"] == []


# ---------------------------------------------- format_plugin_check_report
def test_format_plugin_check_report_minimal_and_lf():
    out = plugin_scaffold.format_plugin_check_report({"ok": True})
    assert "Status: OK" in out and "\r" not in out

    out_warn = plugin_scaffold.format_plugin_check_report(
        {"ok": True, "warnings": ["w1"], "directory_plugins": [], "entry_points": []}
    )
    assert "Status: WARN" in out_warn and "Warnings (1):" in out_warn


# -------------------------------------------------------- init_plugin edge cases
@pytest.mark.parametrize(
    "bad_name",
    [
        "",
        "1abc",
        "a-b",
        "a b",
        "a.b",
        "../evil",
        "a/b",
        "a\\b",
        "class",
        "def",
        "return",
        "import",
        123,
        None,
        True,
    ],
)
def test_init_plugin_rejects_invalid_and_traversal_names(tmp_path, bad_name):
    with pytest.raises(ValueError):
        plugin_scaffold.init_plugin(bad_name, parent_dir=tmp_path)


def test_init_plugin_prefix_naming_and_roundtrip(tmp_path):
    pdir = tmp_path / "plugins"
    pdir.mkdir()
    root = plugin_scaffold.init_plugin("fijera_cell_roi", parent_dir=pdir)
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "fijera-cell-roi"' in pyproject  # no double fijera-fijera- prefix
    assert b"\r" not in (root / "pyproject.toml").read_bytes()

    rep = plugin_scaffold.check_plugins(ijpath=tmp_path, entry_points_provider=[])
    assert rep["ok"] is True and rep["errors"] == [] and rep["warnings"] == []
