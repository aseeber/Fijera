"""Co-install, packaging metadata, and backward-compat shim tests for the 5 example plugins."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

import pytest

from pyfiji import plugins as dir_plugins
from pyfiji.ext import entry_points
from pyfiji.ij1 import analyzer, executer, macro, menus, prefs, program, roi_manager
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent
PLUGINS_ROOT = ROOT / "examples" / "plugins"

REFACTORED_PLUGINS: tuple[tuple[str, str], ...] = (
    ("batch_quant", "fijera_batch_quant"),
    ("bioimaging_suite", "fijera_bioimaging_suite"),
    ("coloc_quant", "fijera_coloc_quant"),
    ("particle_tracker", "fijera_particle_tracker"),
    ("seg_demo", "fijera_seg_demo"),
)

ALL_SHIPPED_PLUGINS: tuple[tuple[str, str], ...] = (
    ("batch_quant", "fijera_batch_quant"),
    ("bioimaging_suite", "fijera_bioimaging_suite"),
    ("coloc_quant", "fijera_coloc_quant"),
    ("ome_io", "ome_io"),
    ("particle_tracker", "fijera_particle_tracker"),
    ("seg_demo", "fijera_seg_demo"),
)


@pytest.fixture(autouse=True)
def _isolated_state(tmp_path: pathlib.Path):
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    WindowManager.reset()
    roi_manager.reset_statics()
    analyzer.get_results_table().reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    try:
        yield
    finally:
        for win in list(WindowManager.get_all_non_image_windows()):
            if hasattr(win, "close"):
                win.close()
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        WindowManager.reset()
        roi_manager.reset_statics()
        analyzer.get_results_table().reset()
        program.reset_system_table()
        macro.set_options(None)
        IJ.logs.clear()
        IJ.statuses.clear()


def _install_package_into_target(plugin_dir: pathlib.Path, target_dir: pathlib.Path) -> list[str]:
    """Install one plugin's declared setuptools packages + dist-info into `target_dir`.

    Raises AssertionError on any file collision against an already-installed package.
    """
    pyproject = tomllib.loads((plugin_dir / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    dist_name = project["name"].replace("-", "_")
    version = project["version"]
    packages = pyproject["tool"]["setuptools"]["packages"]
    ep_table = project["entry-points"]["fijera.plugins"]

    installed_rel_paths: list[str] = []
    for pkg in packages:
        src_pkg = plugin_dir / pkg
        assert src_pkg.is_dir(), f"Missing package directory {src_pkg}"
        for item in sorted(src_pkg.rglob("*")):
            if "__pycache__" in item.parts or item.suffix == ".pyc":
                continue
            rel = pathlib.Path(pkg) / item.relative_to(src_pkg)
            dst = target_dir / rel
            if item.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            else:
                assert not dst.exists(), f"Co-install file collision at {rel.as_posix()}"
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dst)
                installed_rel_paths.append(rel.as_posix())

    dist_info = target_dir / f"{dist_name}-{version}.dist-info"
    assert not dist_info.exists(), f"dist-info collision at {dist_info.name}"
    dist_info.mkdir(parents=True)

    metadata_text = (
        "Metadata-Version: 2.1\n"
        f"Name: {project['name']}\n"
        f"Version: {version}\n"
        f"Requires-Python: {project['requires-python']}\n"
    )
    (dist_info / "METADATA").write_text(metadata_text, encoding="utf-8", newline="\n")
    (dist_info / "WHEEL").write_text(
        "Wheel-Version: 1.0\nGenerator: fijera-coinstall-test\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        encoding="utf-8",
        newline="\n",
    )
    ep_lines = ["[fijera.plugins]"] + [f"{k} = {v}" for k, v in ep_table.items()]
    (dist_info / "entry_points.txt").write_text("\n".join(ep_lines) + "\n", encoding="utf-8", newline="\n")
    installed_rel_paths.extend(
        [
            f"{dist_info.name}/METADATA",
            f"{dist_info.name}/WHEEL",
            f"{dist_info.name}/entry_points.txt",
        ]
    )
    (dist_info / "RECORD").write_text(
        "".join(f"{p},,\n" for p in installed_rel_paths),
        encoding="utf-8",
        newline="\n",
    )
    return installed_rel_paths


def test_five_plugins_metadata_unique_packages_and_ome_io_untouched() -> None:
    """All 5 refactored plugins declare `>=3.10`, `fijera.plugins`, and unique `fijera_<name>` packages."""
    seen_packages: set[str] = set()
    for dir_name, pkg_name in REFACTORED_PLUGINS:
        pdir = PLUGINS_ROOT / dir_name
        pyproject_path = pdir / "pyproject.toml"
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

        assert data["project"]["name"] == f"fijera-{dir_name.replace('_', '-')}"
        assert data["project"]["requires-python"] == ">=3.10"
        eps = data["project"]["entry-points"]["fijera.plugins"]
        assert eps == {dir_name: f"{pkg_name}:get_plugins"}
        assert "pyfiji.plugins" not in data["project"]["entry-points"]

        setuptools_cfg = data["tool"]["setuptools"]
        assert setuptools_cfg.get("packages") == [pkg_name]
        assert "py-modules" not in setuptools_cfg
        assert pkg_name not in seen_packages
        seen_packages.add(pkg_name)

        for check_path in (
            pyproject_path,
            pdir / "pyfiji.config",
            pdir / "plugin.py",
            pdir / pkg_name / "__init__.py",
        ):
            raw = check_path.read_bytes()
            assert b"\r\n" not in raw, f"CRLF found in {check_path}"
            if check_path.suffix == ".py":
                assert raw.decode("utf-8").startswith('"""NOT A TRANSCRIPTION — ')

    # `examples/plugins/ome_io/pyproject.toml` now targets `fijera.plugins`, `>=3.10`, and `fijera-ome-io`.
    ome_dir = PLUGINS_ROOT / "ome_io"
    ome_data = tomllib.loads((ome_dir / "pyproject.toml").read_text(encoding="utf-8"))
    assert ome_data["project"]["name"] == "fijera-ome-io"
    assert ome_data["project"]["requires-python"] == ">=3.10"
    assert ome_data["project"]["entry-points"]["fijera.plugins"] == {"ome_io": "ome_io:get_plugins"}
    assert "pyfiji.plugins" not in ome_data["project"]["entry-points"]
    assert ome_data["tool"]["setuptools"]["packages"] == ["ome_io"]
    for check_path in (
        ome_dir / "pyproject.toml",
        ome_dir / "pyfiji.config",
        ome_dir / "README.md",
        ome_dir / "ome_io" / "__init__.py",
    ):
        raw = check_path.read_bytes()
        assert b"\r\n" not in raw, f"CRLF found in {check_path}"
        if check_path.suffix == ".py":
            assert raw.decode("utf-8").startswith('"""NOT A TRANSCRIPTION — ')


def test_coinstall_all_five_plugins_into_single_target_dir_without_collisions(
    tmp_path: pathlib.Path,
) -> None:
    """Co-installing all 6 shipped plugins into one site-packages dir has zero collisions and discovers all 15 rows."""
    target_dir = tmp_path / "site_packages"
    target_dir.mkdir()

    all_installed: list[str] = []
    for dir_name, _pkg_name in ALL_SHIPPED_PLUGINS:
        all_installed.extend(_install_package_into_target(PLUGINS_ROOT / dir_name, target_dir))

    assert len(all_installed) == len(set(all_installed))
    assert not (target_dir / "plugin.py").exists()

    script = f"""
import importlib
import importlib.metadata
import pathlib
import sys

sys.modules["PySide6"] = None

from pyfiji import api
from pyfiji.ext import entry_points
from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.window_manager import WindowManager

target = pathlib.Path({str(target_dir)!r}).resolve()
prefs.reset()
prefs.set_home_dir({str(tmp_path / 'home')!r})
menus.reset_menu_bar()
menus.menu_bar()

eps = sorted(importlib.metadata.entry_points(group="fijera.plugins"), key=lambda e: e.name)
assert [e.name for e in eps] == [
    "batch_quant",
    "bioimaging_suite",
    "coloc_quant",
    "ome_io",
    "particle_tracker",
    "seg_demo",
], [e.name for e in eps]

for dir_name, pkg_name in {ALL_SHIPPED_PLUGINS!r}:
    mod = importlib.import_module(pkg_name)
    assert pathlib.Path(mod.__file__).resolve().is_relative_to(target)

installed = entry_points.install(menus)
assert len(installed) == 15, installed
for expected in (
    "Batch Folder Quantifier...",
    "Deconvolution (RL-TV / Wiener)...",
    "Colocalization & Costes...",
    "3D Segmentation & Morphology...",
    "LAP Particle Tracking...",
    "Stain Deconvolution & H-Score...",
    "2D Grid Stitching & Registration...",
    "Trainable Pixel Classifier...",
    "Declarative Pipeline Runner...",
    "Colocalization Quantifier...",
    "Open Virtual TIFF / OME-TIFF...",
    "Save as OME-TIFF...",
    "Save as OME-Zarr...",
    "Simple Particle Tracker...",
    "Nuclei Segmentation Demo...",
):
    assert expected in executer.COMMANDS, expected

examples_menu = menus.find_menu("Plugins > Fijera Examples")
assert examples_menu is not None
assert len(examples_menu.items) == 7
bio_menu = menus.find_menu("Plugins > Fijera Bioimaging")
assert bio_menu is not None
assert len(bio_menu.items) == 8

# Smoke-run one command loaded from the co-installed packages
import numpy as np
grad = np.linspace(10.0, 200.0, 16 * 16, dtype=np.float32).reshape(16, 16)
api.from_numpy(grad, title="co1.tif", show=True)
api.from_numpy(grad.copy(), title="co2.tif", show=True)
api.run("Colocalization Quantifier...", "channel_1=co1.tif channel_2=co2.tif threshold_method=None")
rows = api.results_to_dicts()
assert len(rows) == 1 and abs(rows[0]["Pearson_r"] - 1.0) < 1e-6

pyside = [k for k, v in sys.modules.items() if (k == "PySide6" or k.startswith("PySide6.")) and v is not None]
assert not pyside, pyside
print("COINSTALL_OK")
"""
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{target_dir}{os.pathsep}{ROOT / 'src'}"
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(tmp_path),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
    assert "COINSTALL_OK" in proc.stdout


def test_backward_compatible_plugin_shims_via_config_and_direct_load(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`plugin.py` shims support both `pyfiji.config` discovery and `spec_from_file_location`."""
    plugins_dir = tmp_path / "plugins"
    plugins_dir.mkdir()
    for dir_name, _ in REFACTORED_PLUGINS:
        shutil.copytree(PLUGINS_ROOT / dir_name, plugins_dir / dir_name)

    monkeypatch.setattr(menus, "plugins_path", lambda: str(plugins_dir) + os.sep)
    added = dir_plugins.install(menus)
    assert added == 12

    for dir_name, _ in REFACTORED_PLUGINS:
        spec = importlib.util.spec_from_file_location(
            f"compat_shim_{dir_name}",
            PLUGINS_ROOT / dir_name / "plugin.py",
        )
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        descs = mod.get_plugins()
        assert len(descs) >= 1
        assert callable(mod.register_pyfiji_plugin)
