"""Cross-platform GUI menubar, font fallback, one-folder packaging, and 3-OS CI tests (B15-2)."""
from __future__ import annotations

import importlib.util
import pathlib

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontDatabase, QFontInfo

from pyfiji.ij1 import fonts as ij1_fonts
from pyfiji.ui import fonts as ui_fonts
from pyfiji.ui.main_window import MainWindow

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PACKAGING_README = REPO_ROOT / "packaging" / "README.md"


def _load_build_onefolder():
    script_path = REPO_ROOT / "packaging" / "build_onefolder.py"
    spec = importlib.util.spec_from_file_location("_test_crossplat_build_onefolder", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_synthetic_bundle(
    dist_root: pathlib.Path,
    platform: str,
    *,
    macos_style: str = "framework",
    omit_exe: bool = False,
    omit_qt_module: str | None = None,
    omit_license: str | None = None,
    omit_top_license: bool = False,
) -> pathlib.Path:
    """Create a synthetic PyInstaller 6 one-folder bundle under ``dist_root/fijera``."""
    bundle_dir = dist_root / "fijera"
    internal = bundle_dir / "_internal"
    licenses_dir = internal / "pyfiji" / "licenses"
    licenses_dir.mkdir(parents=True, exist_ok=True)

    exe_name = "fijera.exe" if platform == "win32" else "fijera"
    if not omit_exe:
        (bundle_dir / exe_name).write_bytes(b"binary-launcher")

    if not omit_top_license:
        (internal / "LICENSE").write_text("MIT + NO CLAUDE License (MITNC-1.0)\n", encoding="utf-8")
    (internal / "pyfiji" / "CITATION.cff").write_text(
        'cff-version: 1.2.0\ntitle: "Fijera"\nversion: "0.7.0"\n', encoding="utf-8"
    )

    for fname in ("GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md", "OFL-1.1.txt"):
        if fname != omit_license:
            (licenses_dir / fname).write_text(f"{fname}\n", encoding="utf-8")

    qt_lib_dir = internal / "PySide6" / "Qt" / "lib"
    qt_lib_dir.mkdir(parents=True, exist_ok=True)

    for mod in _load_build_onefolder().REQUIRED_QT_MODULES:
        if mod == omit_qt_module:
            continue
        if platform == "win32":
            (internal / "PySide6" / f"Qt6{mod}.dll").write_bytes(b"dll")
        elif platform == "linux":
            (qt_lib_dir / f"libQt6{mod}.so.6").write_bytes(b"so")
        elif platform == "darwin":
            if macos_style == "framework":
                fw_bin = qt_lib_dir / f"Qt{mod}.framework" / "Versions" / "A" / f"Qt{mod}"
                fw_bin.parent.mkdir(parents=True, exist_ok=True)
                fw_bin.write_bytes(b"macho")
            elif macos_style == "dylib":
                (qt_lib_dir / f"libQt6{mod}.6.dylib").write_bytes(b"dylib")
            else:
                (qt_lib_dir / f"Qt{mod}").write_bytes(b"macho")

    return dist_root


# ---------------------------------------------------------------------------
# 1. Cross-platform non-native in-window QMenuBar
# ---------------------------------------------------------------------------

def test_main_window_menubar_is_non_native(app) -> None:
    """`MainWindow` disables native menu bars so macOS and Ubuntu render in-window like Windows."""
    win = MainWindow()
    assert win.menubar.isNativeMenuBar() is False
    assert win.menubar.parent() is win
    assert [a.text() for a in win.menubar.actions()] == [
        "File", "Edit", "Image", "Process", "Analyze", "Plugins", "Window", "Help",
    ]


# ---------------------------------------------------------------------------
# 2. Cross-platform ij_font() resolution & lazy bundled font registration
# ---------------------------------------------------------------------------

def test_ij_font_uses_arial_when_available_and_falls_back_when_absent(
    app, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """`ij_font()` keeps Arial when installed and resolves Liberation Sans / DejaVu Sans when mocked absent."""
    # Case 1: Simulated Windows/macOS with Arial installed -> byte-identical UI_FONT_FAMILIES
    monkeypatch.setattr(
        QFontDatabase,
        "families",
        staticmethod(lambda: ["Arial", "Courier New", "Times New Roman"]),
    )
    f_win = ui_fonts.ij_font(15)
    assert f_win.family() == "Arial"
    assert list(f_win.families()) == list(ij1_fonts.UI_FONT_FAMILIES)
    assert QFontInfo(f_win).pixelSize() == 15

    # Case 2: Simulated Ubuntu/macOS without Arial, with Liberation Sans installed
    monkeypatch.setattr(
        QFontDatabase,
        "families",
        staticmethod(lambda: ["Bitstream Vera Sans", "Liberation Sans", "DejaVu Sans"]),
    )
    f_linux = ui_fonts.ij_font(15)
    assert f_linux.family() == "Liberation Sans"
    assert f_linux.families()[0] == "Liberation Sans"
    assert f_linux.pixelSize() == 15
    assert f_linux.kerning() is False

    # Case 3: Neither Arial nor Liberation Sans, with DejaVu Sans available
    monkeypatch.setattr(
        QFontDatabase,
        "families",
        staticmethod(lambda: ["DejaVu Sans", "FreeSans"]),
    )
    f_dejavu = ui_fonts.ij_font(13)
    assert f_dejavu.family() == "DejaVu Sans"
    assert f_dejavu.families()[0] == "DejaVu Sans"

    # Case 4: None of the physical faces installed -> SansSerif fallback
    monkeypatch.setattr(
        QFontDatabase,
        "families",
        staticmethod(lambda: ["UnrelatedCustomFace"]),
    )
    f_generic = ui_fonts.ij_font(12)
    assert f_generic.family() == "SansSerif"

    # Case 5: Lazy bundled font registration triggers once when bundled fonts dir exists
    fake_fonts_dir = tmp_path / "bundled_fonts"
    fake_fonts_dir.mkdir()
    (fake_fonts_dir / "LiberationSans-Regular.ttf").write_bytes(b"placeholder")
    calls: list[pathlib.Path | str | None] = []

    def fake_register(fonts_dir=None):
        calls.append(fonts_dir)
        return ("Liberation Sans",)

    monkeypatch.setattr(ui_fonts, "BUNDLED_FONTS_DIR", fake_fonts_dir)
    monkeypatch.setattr(ui_fonts, "_REGISTERED_FONT_DIRS", set())
    monkeypatch.setattr(ui_fonts, "register_bundled_fonts", fake_register)

    ui_fonts.ij_font(15)
    ui_fonts.ij_font(13)
    assert len(calls) == 1
    assert pathlib.Path(calls[0]) == fake_fonts_dir


# ---------------------------------------------------------------------------
# 3. Cross-platform build_onefolder executable_name() & verify_bundle()
# ---------------------------------------------------------------------------

def test_executable_name_across_platforms() -> None:
    mod = _load_build_onefolder()
    assert mod.executable_name("win32") == "fijera.exe"
    assert mod.executable_name("linux") == "fijera"
    assert mod.executable_name("darwin") == "fijera"


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_verify_bundle_valid_all_three_platforms(tmp_path: pathlib.Path, platform: str) -> None:
    mod = _load_build_onefolder()
    dist_root = _make_synthetic_bundle(tmp_path / f"valid_{platform}", platform)
    assert mod.verify_bundle(dist_root, platform=platform) == []


def test_verify_bundle_valid_macos_dylib_and_bare_binary(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    dylib_dist = _make_synthetic_bundle(
        tmp_path / "valid_darwin_dylib", "darwin", macos_style="dylib"
    )
    assert mod.verify_bundle(dylib_dist, platform="darwin") == []

    bare_dist = _make_synthetic_bundle(
        tmp_path / "valid_darwin_bare", "darwin", macos_style="bare"
    )
    assert mod.verify_bundle(bare_dist, platform="darwin") == []


@pytest.mark.parametrize("platform", ["win32", "linux", "darwin"])
def test_verify_bundle_rejects_missing_executable_qt_lib_and_licenses(
    tmp_path: pathlib.Path, platform: str
) -> None:
    mod = _load_build_onefolder()

    # Missing executable
    no_exe = _make_synthetic_bundle(tmp_path / f"no_exe_{platform}", platform, omit_exe=True)
    exe_errs = mod.verify_bundle(no_exe, platform=platform)
    expected_exe = "fijera.exe" if platform == "win32" else "fijera"
    assert any(expected_exe in e and "executable" in e for e in exe_errs), exe_errs

    # Missing replaceable Qt6Widgets shared library (LGPLv3 §4(d)(1))
    no_qt = _make_synthetic_bundle(
        tmp_path / f"no_qt_{platform}", platform, omit_qt_module="Widgets"
    )
    qt_errs = mod.verify_bundle(no_qt, platform=platform)
    assert any("Widgets" in e and "LGPLv3" in e for e in qt_errs), qt_errs

    # Missing OFL-1.1.txt notice
    no_ofl = _make_synthetic_bundle(
        tmp_path / f"no_ofl_{platform}", platform, omit_license="OFL-1.1.txt"
    )
    ofl_errs = mod.verify_bundle(no_ofl, platform=platform)
    assert any("OFL-1.1.txt" in e for e in ofl_errs), ofl_errs

    # Missing top-level LICENSE
    no_mit = _make_synthetic_bundle(
        tmp_path / f"no_mit_{platform}", platform, omit_top_license=True
    )
    mit_errs = mod.verify_bundle(no_mit, platform=platform)
    assert any("LICENSE" in e for e in mit_errs), mit_errs


def test_packaging_readme_documents_all_three_platforms() -> None:
    text = PACKAGING_README.read_text(encoding="utf-8")
    for heading in ("### Windows", "### Linux (Ubuntu)", "### macOS"):
        assert heading in text, f"packaging/README.md missing {heading!r}"
    assert "dist\\fijera\\fijera.exe" in text
    assert "dist/fijera/fijera" in text
    assert "libQt6Core.so*" in text
    assert "Qt6Core.dll" in text


# ---------------------------------------------------------------------------
# 4. Expanded 3-OS GitHub Actions CI checks
# ---------------------------------------------------------------------------

def test_ci_workflow_runs_release_check_macro_corpus_and_3os_packaging() -> None:
    raw = CI_WORKFLOW.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/ci.yml must use LF line endings"
    text = raw.decode("utf-8")

    # 3-OS test matrix includes release_check.py, macro_corpus.py, and expanded Tier-1 tests
    assert "python packaging/release_check.py" in text
    assert "python benchmarks/macro_corpus.py" in text
    for test_file in (
        "tests/test_crossplat_ui_pkg.py",
        "tests/test_macro_corpus.py",
        "tests/test_example_plugins.py",
        "tests/test_virtual_stack_ext.py",
        "tests/test_release_docs.py",
    ):
        assert test_file in text, f"ci.yml missing expanded Tier-1 test {test_file}"

    # Packaging job covers all 3 OSes and runs verify_wheel
    pkg_section = text.split("\n  packaging:\n", 1)[1]
    for os_label in ("ubuntu-latest", "macos-latest", "windows-latest"):
        assert os_label in pkg_section, f"packaging job missing {os_label}"
    assert "verify_wheel" in pkg_section
    assert "packaging/build_onefolder.py --check" in pkg_section


# ---------------------------------------------------------------------------
# 4. Third-party licence notices inside the one-folder bundle
# ---------------------------------------------------------------------------

def _write_dist_info(root: pathlib.Path, name: str, version: str, licence: str | None) -> None:
    info = root / f"{name}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Name: {name}\n", encoding="utf-8")
    if licence:
        (info / "licenses").mkdir()
        (info / "licenses" / licence).write_text("licence text\n", encoding="utf-8")


def test_dependency_licences_found_in_bundle(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    internal = tmp_path / "fijera" / "_internal"
    for name in mod.BUNDLED_DISTRIBUTIONS:
        _write_dist_info(internal, name, "1.0", licence="LICENSE")
    assert mod.find_missing_dependency_licenses(tmp_path / "fijera") == []
    found = mod.dependency_licence_files(tmp_path / "fijera")
    assert {name: [f.name for f in files] for name, files in found.items()} == {
        name: ["LICENSE"] for name in mod.BUNDLED_DISTRIBUTIONS
    }


def _write_required_dist_infos(mod, internal: pathlib.Path) -> None:
    for name in mod.BUNDLED_DISTRIBUTIONS:
        _write_dist_info(internal, name, "1.0", licence="LICENSE")


def test_bundle_without_imagecodecs_is_not_failed_for_its_notice(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    internal = tmp_path / "fijera" / "_internal"
    _write_required_dist_infos(mod, internal)
    assert mod.bundle_has_imagecodecs(tmp_path / "fijera") is False
    assert mod.find_missing_dependency_licenses(tmp_path / "fijera") == []


@pytest.mark.parametrize(
    "artifact", ["imagecodecs/__init__.py", "imagecodecs.libs/x.txt", "_imagecodecs.cp310-win_amd64.pyd",
                 "libimagecodecs.so", "imagecodecs-2024.12.30.dist-info/METADATA"],
)
def test_bundle_with_imagecodecs_artifact_requires_its_notice(
    tmp_path: pathlib.Path, artifact: str
) -> None:
    mod = _load_build_onefolder()
    internal = tmp_path / "fijera" / "_internal"
    _write_required_dist_infos(mod, internal)
    target = internal / artifact
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("x\n", encoding="utf-8")
    assert mod.bundle_has_imagecodecs(tmp_path / "fijera") is True
    errors = mod.find_missing_dependency_licenses(tmp_path / "fijera")
    assert len(errors) == 1 and errors[0].startswith("missing imagecodecs licence notices"), errors


def test_bundle_with_imagecodecs_and_notice_passes(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    internal = tmp_path / "fijera" / "_internal"
    _write_required_dist_infos(mod, internal)
    (internal / "imagecodecs").mkdir()
    (internal / "imagecodecs" / "__init__.py").write_text("", encoding="utf-8")
    _write_dist_info(internal, "imagecodecs", "2024.12.30", licence="LICENSE")
    assert mod.find_missing_dependency_licenses(tmp_path / "fijera") == []

    # A dist-info with no licence file is rejected, with the same wording as the others.
    other = tmp_path / "other" / "_internal"
    _write_required_dist_infos(mod, other)
    (other / "imagecodecs").mkdir()
    _write_dist_info(other, "imagecodecs", "2024.12.30", licence=None)
    errors = mod.find_missing_dependency_licenses(tmp_path / "other")
    assert len(errors) == 1 and "imagecodecs" in errors[0] and "no licence file" in errors[0], errors


def test_dependency_licences_name_what_is_missing(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    internal = tmp_path / "fijera" / "_internal"
    absent, unlicensed, *rest = mod.BUNDLED_DISTRIBUTIONS
    # Present but carrying no licence file, and spelled the way a wheel may spell it.
    _write_dist_info(internal, unlicensed.capitalize(), "2.0", licence=None)
    for name in rest:
        _write_dist_info(internal, name, "1.0", licence="COPYING.txt")
    errors = mod.find_missing_dependency_licenses(tmp_path / "fijera")
    assert len(errors) == 2
    assert f"no {absent}-*.dist-info" in errors[0]
    assert errors[1].startswith(f"missing {unlicensed} licence notices") and "no licence file" in errors[1]
