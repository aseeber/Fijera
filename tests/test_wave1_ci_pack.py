"""Zero-Qt contract tests for Wave 1 Track 4 (CI mypy, extras, release_check, PyInstaller spec)."""
from __future__ import annotations

import ast
import importlib.util
import pathlib
import re
from typing import Any

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
CI_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SPEC_PATH = REPO_ROOT / "packaging" / "fijera.spec"
RELEASE_CHECK_PATH = REPO_ROOT / "packaging" / "release_check.py"
BUILD_ONEFOLDER_PATH = REPO_ROOT / "packaging" / "build_onefolder.py"
HANDOVER_PATH = REPO_ROOT / "docs" / "agents" / "handover.md"


def _load_module(name: str, path: pathlib.Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_pyproject() -> dict[str, Any]:
    raw = PYPROJECT_PATH.read_bytes()
    assert b"\r\n" not in raw, "pyproject.toml must use LF line endings"
    return tomllib.loads(raw.decode("utf-8"))


def _extract_spec_namespace() -> dict[str, Any]:
    """Evaluate pure constants and helper functions from `packaging/fijera.spec` without PyInstaller."""
    source = SPEC_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(SPEC_PATH))
    selected: list[ast.stmt] = []
    wanted_names = {
        "_IMAGECODECS_LZW_SUBMODULES",
        "_QT_EXCLUDES",
        "_PRUNED_QT_DIRS",
        "_PRUNED_QT_FILES",
    }
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = {t.id for t in node.targets if isinstance(t, ast.Name)}
            if targets & wanted_names:
                selected.append(node)
        elif isinstance(node, ast.FunctionDef) and node.name == "_is_pruned_qt_entry":
            selected.append(node)
    mod_ast = ast.Module(body=selected, type_ignores=[])
    ast.fix_missing_locations(mod_ast)
    ns: dict[str, Any] = {}
    exec(compile(mod_ast, str(SPEC_PATH), "exec"), ns)
    return ns


# ---------------------------------------------------------------------------
# 1. pyproject.toml: mypy dev deps, [fast] & [science] extras, [tool.mypy]
# ---------------------------------------------------------------------------


def test_pyproject_mypy_and_fast_science_extras() -> None:
    data = _load_pyproject()
    project = data["project"]
    opt_deps = project["optional-dependencies"]
    dep_groups = data["dependency-groups"]

    # mypy declared in both [dependency-groups] dev and [project.optional-dependencies] dev
    assert any(
        isinstance(dep, str) and dep.lower().startswith("mypy")
        for dep in dep_groups["dev"]
    ), f"mypy missing from [dependency-groups] dev: {dep_groups['dev']!r}"
    assert any(
        dep.lower().startswith("mypy") for dep in opt_deps["dev"]
    ), f"mypy missing from [project.optional-dependencies] dev: {opt_deps['dev']!r}"

    # [fast] extra: scipy + imagecodecs, no upper caps
    assert "fast" in opt_deps
    fast_deps = [d.lower() for d in opt_deps["fast"]]
    for expected in ("scipy", "imagecodecs"):
        assert any(d.startswith(expected) for d in fast_deps), (
            f"[fast] missing {expected!r}: {opt_deps['fast']!r}"
        )
    assert all("<" not in dep for dep in opt_deps["fast"]), (
        f"[fast] must not declare upper caps: {opt_deps['fast']!r}"
    )

    # [science] extra: scipy, dask[array], xarray, pandas, anndata, h5py, no upper caps
    assert "science" in opt_deps
    science_deps = [d.lower() for d in opt_deps["science"]]
    for expected in ("scipy", "dask[array]", "xarray", "pandas", "anndata", "h5py"):
        assert any(d.startswith(expected) for d in science_deps), (
            f"[science] missing {expected!r}: {opt_deps['science']!r}"
        )
    assert all("<" not in dep for dep in opt_deps["science"]), (
        f"[science] must not declare upper caps: {opt_deps['science']!r}"
    )

    # [tool.mypy] covers core + non-#693 clean modules and never encroaches on src/pyfiji/ext/
    mypy_files = data["tool"]["mypy"]["files"]
    for mod_path in (
        "src/fijera",
        "src/ij",
        "src/pyfiji/__main__.py",
        "src/pyfiji/api.py",
        "src/pyfiji/bench_core.py",
        "src/pyfiji/plugins.py",
    ):
        assert mod_path in mypy_files, f"[tool.mypy] files missing {mod_path!r}"
    assert not any("src/pyfiji/ext" in entry for entry in mypy_files), (
        f"newcomer issue #693 owns src/pyfiji/ext/ typing: {mypy_files!r}"
    )


def test_ci_workflow_has_blocking_sha_pinned_typecheck_job() -> None:
    raw = CI_WORKFLOW_PATH.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/ci.yml must use LF line endings"
    text = raw.decode("utf-8")

    match = re.search(
        r"^  typecheck:\n(.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)",
        text,
        re.M | re.S,
    )
    assert match is not None, ".github/workflows/ci.yml missing blocking `typecheck` job"
    job = match.group(0)

    assert "continue-on-error: true" not in job
    assert "runs-on: ubuntu-latest" in job
    assert "persist-credentials: false" in job
    assert re.search(r"actions/checkout@[0-9a-f]{40}\s+#\s*v4\b", job)
    assert re.search(r"actions/setup-python@[0-9a-f]{40}\s+#\s*v5\b", job)
    assert "mypy --config-file pyproject.toml" in job
    assert '"numpy>=1.24"' in job
    # Read-only permissions are inherited from top-level `permissions: contents: read`
    assert "write" not in job


# ---------------------------------------------------------------------------
# 2. packaging/release_check.py: dynamic Layer-B + bench_core discovery
# ---------------------------------------------------------------------------


def test_release_check_auto_discovers_all_ext_modules_and_bench_core(
    tmp_path: pathlib.Path,
) -> None:
    rc = _load_module("_wave1_release_check", RELEASE_CHECK_PATH)

    ext_dir = REPO_ROOT / "src" / "pyfiji" / "ext"
    expected_ext = {
        f"pyfiji.ext.{p.stem}"
        for p in ext_dir.glob("*.py")
        if p.stem != "__init__" and not p.stem.startswith("_")
    }
    assert len(expected_ext) >= 39

    discovered = rc.discover_display_free_modules()
    assert rc.PUBLIC_DISPLAY_FREE_MODULES == discovered
    assert len(discovered) == len(set(discovered)), "duplicate entries in discovered modules"
    assert expected_ext <= set(discovered)
    assert "pyfiji.bench_core" in discovered
    assert {"fijera", "fijera.api", "pyfiji", "pyfiji.api", "pyfiji.ext", "ij"} <= set(discovered)

    # Confirm the previously unprobed Layer-B modules are now included
    for newly_probed in (
        "pyfiji.bench_core",
        "pyfiji.ext.annotations",
        "pyfiji.ext.assay_qc",
        "pyfiji.ext.display",
        "pyfiji.ext.entry_points",
        "pyfiji.ext.optics",
        "pyfiji.ext.plugin_scaffold",
        "pyfiji.ext.reproducibility",
        "pyfiji.ext.samples",
        "pyfiji.ext.single_cell",
    ):
        assert newly_probed in discovered, f"missing newly discovered module: {newly_probed}"

    # Dynamic discovery on a synthetic src/ tree picks up new ext modules and skips private files
    fake_ext = tmp_path / "pyfiji" / "ext"
    fake_ext.mkdir(parents=True)
    (fake_ext / "__init__.py").write_text("", encoding="utf-8")
    (fake_ext / "_internal_helper.py").write_text("", encoding="utf-8")
    (fake_ext / "alpha.py").write_text("", encoding="utf-8")
    (fake_ext / "zeta.py").write_text("", encoding="utf-8")

    synthetic = rc.discover_display_free_modules(tmp_path)
    assert "pyfiji.ext.alpha" in synthetic
    assert "pyfiji.ext.zeta" in synthetic
    assert "pyfiji.bench_core" in synthetic
    assert "pyfiji.ext.__init__" not in synthetic
    assert "pyfiji.ext._internal_helper" not in synthetic
    assert synthetic.index("pyfiji.ext.alpha") < synthetic.index("pyfiji.ext.zeta")

    # End-to-end display-free subprocess probe passes with zero PySide6 imports
    assert rc.check_display_free_imports() == []


# ---------------------------------------------------------------------------
# 3. packaging/fijera.spec: Qt excludes/pruning & narrowed imagecodecs LZW
# ---------------------------------------------------------------------------


def test_fijera_spec_qt_excludes_pruning_and_narrow_imagecodecs() -> None:
    raw = SPEC_PATH.read_bytes()
    assert b"\r\n" not in raw, "packaging/fijera.spec must use LF line endings"
    spec_text = raw.decode("utf-8")
    ast.parse(spec_text, filename=str(SPEC_PATH))

    ns = _extract_spec_namespace()
    qt_excludes = set(ns["_QT_EXCLUDES"])

    for unused_mod in (
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtOpenGL",
        "PySide6.QtSql",
        "PySide6.QtNetwork",
        "PySide6.QtTest",
        "PySide6.QtMultimedia",
        "PySide6.QtDesigner",
        "PySide6.QtSvg",
        "PySide6.QtDBus",
        "PySide6.QtXml",
    ):
        assert unused_mod in qt_excludes, f"fijera.spec missing Qt exclude: {unused_mod}"

    for required_mod in (
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
        "PySide6.QtPrintSupport",
    ):
        assert required_mod not in qt_excludes, f"required Qt module excluded: {required_mod}"

    # Narrowed imagecodecs collection (no wholesale collect_submodules("imagecodecs"))
    assert 'collect_submodules("imagecodecs")' not in spec_text
    assert "collect_submodules('imagecodecs')" not in spec_text
    assert 'copy_metadata("imagecodecs")' in spec_text
    lzw_mods = set(ns["_IMAGECODECS_LZW_SUBMODULES"])
    for expected in (
        "imagecodecs",
        "imagecodecs._imcd",
        "imagecodecs._shared",
        "imagecodecs._lzw",
    ):
        assert expected in lzw_mods, f"narrowed imagecodecs list missing {expected!r}"

    # Binary/data filter strips unused Qt bloat while preserving core DLLs, plugins, and notices
    assert "a.binaries[:]" in spec_text and "a.datas[:]" in spec_text
    is_pruned = ns["_is_pruned_qt_entry"]

    for should_prune in (
        "PySide6/qml/QtQuick/qmldir",
        "PySide6\\qml\\QtQuick\\libqtquick2plugin.dll",
        "PySide6/Qt/qml/QtQml/qmldir",
        "PySide6/translations/qtbase_de.qm",
        "PySide6/Qt/translations/qtbase_fr.qm",
        "PySide6/metatypes/qt6core_metatypes.json",
        "PySide6/Qt/metatypes/qt6gui_metatypes.json",
        "PySide6/opengl32sw.dll",
        "opengl32sw.dll",
        "PySide6\\OPENGL32SW.DLL",
    ):
        assert is_pruned(should_prune) is True, f"expected pruned: {should_prune!r}"

    for should_keep in (
        "PySide6/Qt6Core.dll",
        "PySide6/Qt6Gui.dll",
        "PySide6/Qt6Widgets.dll",
        "PySide6/Qt6PrintSupport.dll",
        "PySide6/Qt/lib/libQt6PrintSupport.so.6",
        "PySide6/Qt/lib/QtPrintSupport.framework/Versions/A/QtPrintSupport",
        "PySide6/plugins/platforms/qwindows.dll",
        "PySide6/plugins/styles/qmodernwindowsstyle.dll",
        "PySide6/plugins/printsupport/windowsprintersupport.dll",
        "pyfiji/licenses/LGPL-3.0.txt",
        "pyfiji/licenses/GPL-3.0.txt",
        "pyfiji/licenses/NOTICE.md",
        "pyfiji/licenses/OFL-1.1.txt",
        "LICENSE",
        "imagecodecs-2026.11.11.dist-info/licenses/LICENSE",
        "numpy-2.2.6.dist-info/LICENSE.txt",
    ):
        assert is_pruned(should_keep) is False, f"must be preserved: {should_keep!r}"


# ---------------------------------------------------------------------------
# 4. packaging/build_onefolder.py: PrintSupport in REQUIRED_QT_MODULES
# ---------------------------------------------------------------------------


def _make_bundle(
    dist_root: pathlib.Path,
    platform: str,
    *,
    qt_modules: tuple[str, ...],
    macos_style: str = "framework",
) -> pathlib.Path:
    bundle_dir = dist_root / "fijera"
    internal = bundle_dir / "_internal"
    licenses_dir = internal / "pyfiji" / "licenses"
    licenses_dir.mkdir(parents=True, exist_ok=True)
    (bundle_dir / ("fijera.exe" if platform == "win32" else "fijera")).write_bytes(b"exe")
    (internal / "LICENSE").write_text("MITNC-1.0\n", encoding="utf-8")
    (internal / "pyfiji" / "CITATION.cff").write_text(
        'cff-version: 1.2.0\ntitle: "Fijera"\nversion: "0.7.0"\n', encoding="utf-8"
    )
    for fname in ("GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md", "OFL-1.1.txt"):
        (licenses_dir / fname).write_text(f"{fname}\n", encoding="utf-8")

    qt_lib_dir = internal / "PySide6" / "Qt" / "lib"
    qt_lib_dir.mkdir(parents=True, exist_ok=True)
    for mod in qt_modules:
        if platform == "win32":
            (internal / "PySide6" / f"Qt6{mod}.dll").write_bytes(b"dll")
        elif platform == "linux":
            (qt_lib_dir / f"libQt6{mod}.so.6").write_bytes(b"so")
        elif platform == "darwin":
            if macos_style == "framework":
                fw = qt_lib_dir / f"Qt{mod}.framework" / "Versions" / "A" / f"Qt{mod}"
                fw.parent.mkdir(parents=True, exist_ok=True)
                fw.write_bytes(b"macho")
            elif macos_style == "dylib":
                (qt_lib_dir / f"libQt6{mod}.6.dylib").write_bytes(b"dylib")
            else:
                (qt_lib_dir / f"Qt{mod}").write_bytes(b"macho")
    return dist_root


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_build_onefolder_requires_printsupport_across_platforms(
    tmp_path: pathlib.Path, platform: str
) -> None:
    mod = _load_module("_wave1_build_onefolder", BUILD_ONEFOLDER_PATH)
    assert mod.REQUIRED_QT_MODULES == ("Core", "Gui", "Widgets", "PrintSupport")

    ok_root = _make_bundle(
        tmp_path / f"ok_{platform}",
        platform,
        qt_modules=mod.REQUIRED_QT_MODULES,
    )
    assert mod.verify_bundle(ok_root, platform=platform) == []

    missing_ps = _make_bundle(
        tmp_path / f"no_ps_{platform}",
        platform,
        qt_modules=("Core", "Gui", "Widgets"),
    )
    errs = mod.verify_bundle(missing_ps, platform=platform)
    assert len(errs) == 1 and "PrintSupport" in errs[0] and "LGPLv3" in errs[0], errs


# ---------------------------------------------------------------------------
# 5. docs/agents/handover.md: synced v0.7.0-rc port_barrier def count (9,886)
# ---------------------------------------------------------------------------


def test_handover_def_count_synced_to_v070_rc() -> None:
    raw = HANDOVER_PATH.read_bytes()
    assert b"\r\n" not in raw, "docs/agents/handover.md must use LF line endings"
    text = raw.decode("utf-8")
    assert "9,886" in text
    assert "9,859" in text
    assert "9,776" in text
    assert "9,384" in text
    assert "9,225" not in text
