"""Public Fijera brand, `fijera` alias namespace, CLI, entry points, and metadata checks."""
from __future__ import annotations

import importlib
import importlib.metadata
import json
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _subprocess_env() -> dict[str, str]:
    import os

    env = os.environ.copy()
    src_str = str(SRC_ROOT)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


_POOLED: dict[str, object] = {}


def _import_probe(module_name: str) -> str:
    return (
        "import importlib, sys\n"
        f"importlib.import_module({module_name!r})\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "assert qt == [], qt\n"
    )


def _cli_probe(argv: list[str]) -> str:
    return (
        "import sys\n"
        "from fijera.__main__ import main\n"
        "try:\n"
        f"    rc = main({argv!r})\n"
        "except SystemExit as exc:\n"
        "    rc = exc.code\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )


def _probe_for(item) -> str | None:
    if item.originalname == "test_fijera_display_free_imports_never_load_pyside6":
        return _import_probe(item.callspec.params["module_name"])
    if item.originalname == "test_fijera_cli_headless_flags_and_zero_pyside6":
        return _cli_probe(item.callspec.params["argv"])
    return None


def _run_probe(probe: str):
    try:
        return subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            env=_subprocess_env(),
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:  # re-raised in the owning test
        return exc


def _pooled_probe(request):
    """Run this module's *selected* subprocess probes concurrently, once; `-k` runs only its own."""
    if not _POOLED:
        jobs = {
            it.nodeid: probe
            for it in request.session.items
            if it.module is request.module and (probe := _probe_for(it)) is not None
        }
        with ThreadPoolExecutor(max_workers=4) as pool:
            _POOLED.update(zip(jobs, pool.map(_run_probe, jobs.values()), strict=True))
    result = _POOLED[request.node.nodeid]
    if isinstance(result, Exception):
        raise result
    return result


def test_fijera_alias_identity_and_live_mutation_roundtrip():
    import fijera
    import fijera.api
    import fijera.ext.deconvolution
    import fijera.ij1
    import fijera.ij1.macro as fijera_macro
    import pyfiji
    import pyfiji.api
    from pyfiji.ij1 import macro as pyfiji_macro

    assert fijera.__version__ == pyfiji.__version__ == "0.7.0"
    assert fijera.api.open_image is pyfiji.api.open_image
    assert fijera.ext.deconvolution.gaussian_psf is not None
    assert pyfiji.api.__name__ == "pyfiji.api"
    assert fijera.api.__name__ == "fijera.api"
    assert type(sys.modules["fijera.ij1.macro"]).__name__ == "_AliasModule"
    assert object.__getattribute__(sys.modules["fijera.ij1.macro"], "_target") is sys.modules["pyfiji.ij1.macro"]
    assert pyfiji.ij1.macro is sys.modules["pyfiji.ij1.macro"]

    # Live attribute mutation & options propagate cleanly across fijera.ij1.macro <-> pyfiji.ij1.macro
    orig = pyfiji_macro.batch_mode
    orig_opts = pyfiji_macro.get_options()
    try:
        fijera_macro.batch_mode = not orig
        assert pyfiji_macro.batch_mode is (not orig)
        pyfiji_macro.batch_mode = orig
        assert fijera_macro.batch_mode is orig
        fijera_macro.set_options("x=1")
        assert sys.modules["pyfiji.ij1.macro"].get_options() == "x=1 "
    finally:
        pyfiji_macro.batch_mode = orig
        fijera_macro.set_options(orig_opts)

    # `from fijera.api import *` exposes public API symbols cleanly
    ns: dict[str, object] = {}
    exec("from fijera.api import *", ns)
    assert "open_image" in ns and "to_numpy" in ns

    # Submodule roundtrip via fijera.api functions works identically
    imp = fijera.api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="fijera_probe")
    assert np.shares_memory(fijera.api.to_numpy(imp), pyfiji.api.to_numpy(imp))

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("fijera.nonexistent_submodule_xyz")
    with pytest.raises(AttributeError):
        _ = fijera.nonexistent_root_xyz


@pytest.mark.parametrize(
    "module_name",
    ["fijera", "fijera.api", "fijera.ext", "fijera.ext.colocalization", "fijera.ij1"],
)
def test_fijera_display_free_imports_never_load_pyside6(module_name: str, request):
    proc = _pooled_probe(request)
    assert proc.returncode == 0, f"{module_name}: stdout={proc.stdout!r} stderr={proc.stderr!r}"


@pytest.mark.parametrize(
    "argv",
    [
        ["--version"],
        ["--info"],
        ["--info", "--json"],
        ["--list-plugins"],
        ["--no-prefs", "--batch", "--eval", "print(1+2);"],
    ],
)
def test_fijera_cli_headless_flags_and_zero_pyside6(argv: list[str], request):
    proc = _pooled_probe(request)
    assert proc.returncode == 0, f"argv={argv!r} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    if argv == ["--version"]:
        assert proc.stdout.strip() == "Fijera 0.7.0"
    elif argv == ["--info"]:
        assert "Fijera 0.7.0" in proc.stdout
        assert "fijera.plugins" in proc.stdout
    elif argv == ["--info", "--json"]:
        data = json.loads(proc.stdout)
        assert data["fijera_version"] == "0.7.0"
        assert data["pyfiji_version"] == "0.7.0"
    elif argv == ["--list-plugins"]:
        assert "fijera.plugins" in proc.stdout
    elif "--eval" in argv:
        assert proc.stdout.strip() == "3"


def test_fijera_plugins_entry_point_group_discovery_and_bare_invented_zero(monkeypatch):
    from pyfiji.ext import entry_points
    from pyfiji.ij1 import executer, menus

    menus.reset_menu_bar()
    menus.menu_bar()
    saved_commands = dict(executer.COMMANDS)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)

    seen_calls: list[str] = []
    fake_ep = SimpleNamespace(
        name="fijera_demo_plugin",
        value="fijera_demo_plugin:run",
        group="fijera.plugins",
        load=lambda: {
            "menu": "Plugins>FijeraExt",
            "label": "Fijera Smoke Action",
            "command": lambda arg: seen_calls.append(arg),
            "arg": "ok",
        },
    )

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "fijera.plugins" else []

    try:
        # Bare install without entry points installs 0 rows
        assert entry_points.install(menus, entry_points_provider=lambda _g: []) == []

        monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())
        discovered = entry_points.discover()
        assert [ep.name for ep in discovered] == ["fijera_demo_plugin"]

        added = entry_points.install(menus)
        assert added == ["Fijera Smoke Action"]
        executer.run("Fijera Smoke Action")
        assert seen_calls == ["ok"]
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        menus.reset_menu_bar()


def test_fijera_brand_metadata_and_wordmarks_lf():
    checks = (
        ("packaging/conda-recipe/meta.yaml", ('{% set name = "fijera" %}', '{% set version = "0.7.0" %}', "Fijera")),
        ("CITATION.cff", ('title: "Fijera"', "Fijera")),
        ("docs/images/logo-wordmark-light.svg", ('<title id="title">Fijera</title>', ">Fijera</text>")),
        ("docs/images/logo-wordmark-dark.svg", ('<title id="title">Fijera</title>', ">Fijera</text>")),
    )
    for rel, tokens in checks:
        path = REPO_ROOT / rel
        assert path.is_file(), f"missing {rel}"
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{rel} must use LF line endings"
        text = raw.decode("utf-8")
        for tok in tokens:
            assert tok in text, f"{rel} missing {tok!r}"
