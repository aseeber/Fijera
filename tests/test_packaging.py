"""Packaging, licence, version, wheel, and PyInstaller one-folder verification tests."""
from __future__ import annotations

import ast
import importlib.metadata
import importlib.util
import os
import pathlib
import subprocess
import sys
import tarfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
NOTICES = ("GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md", "OFL-1.1.txt", "PSF-2.0.txt", "FDLIBM.txt")
WHEEL_REQUIREMENTS = (
    "numpy>=1.24",
    "tifffile>=2023.7.10",
    "Pillow>=10",
    "simplejpeg>=1.9",
    "imagecodecs>=2024.12.30; extra == 'codecs'",
    "readlif>=0.6.5; extra == 'lif-gpl'",
    "PySide6-Essentials>=6.5; (sys_platform != 'linux' or python_version >= '3.11') and extra == 'gui'",
)


def _load_pyproject() -> dict:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def _load_build_onefolder():
    script_path = REPO_ROOT / "packaging" / "build_onefolder.py"
    spec = importlib.util.spec_from_file_location("_test_build_onefolder", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _worktree_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


def _run_concurrently(argvs: list[list[str]], env: dict[str, str], timeout: int) -> list:
    """Run independent subprocesses in a bounded pool; results keep input order."""

    def _one(argv: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(
            argv,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(_one, argvs))


def _make_synthetic_wheel(
    path: pathlib.Path,
    *,
    version: str = "0.7.0",
    omit: set[str] | None = None,
    name: str = "fijera",
    entry_points: str | None = None,
    requirements: tuple[str, ...] = WHEEL_REQUIREMENTS,
) -> pathlib.Path:
    omit_set = omit or set()
    if entry_points is None:
        entry_points = (
            "[console_scripts]\n"
            "fijera = fijera.__main__:main\n"
            "pyfiji=pyfiji.__main__:main\n"
            "\n"
            "[napari.manifest]\n"
            "fijera = pyfiji.ext:napari.yaml\n"
        )
    entries = {
        "fijera/__init__.py": f'__version__ = "{version}"\n',
        "fijera/__main__.py": "def main(): return 0\n",
        "fijera/_alias.py": "",
        "pyfiji/__init__.py": f'__version__ = "{version}"\n',
        "pyfiji/__main__.py": "def main(): return 0\n",
        "pyfiji/api.py": "",
        "pyfiji/CITATION.cff": 'cff-version: 1.2.0\ntitle: "Fijera"\nversion: "0.7.0"\n',
        "pyfiji/ext/napari.yaml": "name: fijera\n",
        "ij/__init__.py": "",
        "fijera/py.typed": "",
        "pyfiji/py.typed": "",
        "ij/py.typed": "",
        "pyfiji/ij1/IJ_Props.txt": "data\n",
        "pyfiji/ij1/dicom_dictionary.txt": "data\n",
        "pyfiji/ij1/font_advances.txt": "data\n",
        "pyfiji/ij1/glyph_ink.txt": "data\n",
        "pyfiji/ij1/glyph_pixels.txt": "data\n",
        "pyfiji/ij1/glyph_pixels_grey.txt": "data\n",
        "pyfiji/ij1/glyph_rotated_grey.txt": "data\n",
        "pyfiji/ij1/glyph_serif.txt": "data\n",
        "pyfiji/ij1/text_blend.txt": "data\n",
        **{f"pyfiji/licenses/{name}": name for name in NOTICES},
        f"fijera-{version}.dist-info/METADATA": (
            f"Metadata-Version: 2.3\nName: {name}\nVersion: {version}\n"
            "Requires-Python: >=3.10\n"
            "Provides-Extra: gui\n"
            "Provides-Extra: codecs\n"
            "Provides-Extra: fast\n"
            "Provides-Extra: science\n"
            "Provides-Extra: formats\n"
            "Provides-Extra: lif-gpl\n"
            "Provides-Extra: all\n"
            "Provides-Extra: dev\n"
            "Provides-Extra: docs\n"
            "Provides-Extra: packaging\n"
            + "".join(f"Requires-Dist: {requirement}\n" for requirement in requirements)
        ),
        f"fijera-{version}.dist-info/entry_points.txt": entry_points,
        f"fijera-{version}.dist-info/licenses/LICENSE": "MIT License\n",
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            if name not in omit_set:
                zf.writestr(name, content)
    return path


def test_mitnc_license_file_and_third_party_notices() -> None:
    license_path = REPO_ROOT / "LICENSE"
    assert license_path.is_file(), "top-level LICENSE file is missing"
    raw = license_path.read_bytes()
    assert b"\r\n" not in raw, "LICENSE must use LF line endings"
    text = raw.decode("utf-8")
    assert "MIT + NO CLAUDE License (MITNC-1.0)" in text
    assert "SPDX-License-Identifier: LicenseRef-MITNC-1.0" in text
    assert "Copyright (c) 2026 A. Seeber and Fijera contributors" in text

    licenses_dir = REPO_ROOT / "licenses"
    for name in NOTICES:
        assert (licenses_dir / name).is_file(), f"licenses/{name} must remain intact"
    notice = (licenses_dir / "NOTICE.md").read_text(encoding="utf-8")
    sun = (licenses_dir / "FDLIBM.txt").read_text(encoding="utf-8").strip()
    assert "Copyright (C) 1993 by Sun Microsystems, Inc." in sun
    assert sun in notice
    assert sun in (REPO_ROOT / "src/pyfiji/ij1/strict_math.py").read_text(encoding="utf-8")
    assert "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in (
        licenses_dir / "PSF-2.0.txt"
    ).read_text(encoding="utf-8")
    for module in _load_build_onefolder().REQUIRED_QT_MODULES:
        assert f"Qt{module}" in notice and f"Qt6{module}" in notice
    for term in ("LGPL-SOURCE-MANIFEST.txt", "PSF-2.0.txt", "FDLIBM.txt", "qwindows"):
        assert term in notice


def test_pyproject_packaging_metadata() -> None:
    import fijera
    import pyfiji

    data = _load_pyproject()
    project = data["project"]
    assert project["name"] == "fijera"
    assert project["version"] == "0.7.0"
    assert project["version"] == fijera.__version__ == pyfiji.__version__
    assert project["license"] == "LicenseRef-MITNC-1.0"
    assert project["license-files"] == ["LICENSE"]
    assert project["scripts"]["fijera"] == "fijera.__main__:main"
    assert project["scripts"]["pyfiji"] == "pyfiji.__main__:main"

    extras = project["optional-dependencies"]
    assert extras["lif-gpl"] == ["readlif>=0.6.5"]
    assert not any(dep.lower().startswith("readlif") for dep in project["dependencies"])
    assert {
        name for name, deps in extras.items()
        if any(dep.lower().startswith("readlif") for dep in deps)
    } == {"lif-gpl"}
    assert "packaging" in extras
    assert any("pyinstaller" in dep.lower() for dep in extras["packaging"])

    wheel = data["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert wheel["packages"] == ["src/fijera", "src/pyfiji", "src/ij"]
    assert wheel["force-include"]["licenses"] == "pyfiji/licenses"

    for pkg_dir in wheel["packages"]:
        assert (REPO_ROOT / pkg_dir / "__init__.py").is_file()


def test_version_bump_across_pyfiji_and_ij() -> None:
    import fijera
    import pyfiji
    from ij import IJ
    from pyfiji.ij1 import ij as ij1_ij

    pyproject_version = _load_pyproject()["project"]["version"]
    assert pyproject_version == "0.7.0"
    assert fijera.__version__ == "0.7.0"
    assert pyfiji.__version__ == "0.7.0"
    assert pyfiji.__version__ == pyproject_version
    assert ij1_ij.get_version() == "0.7.0/1.54p"
    assert IJ.getVersion() == "0.7.0/1.54p"


def test_pyinstaller_spec_and_build_script_check() -> None:
    spec_path = REPO_ROOT / "packaging" / "fijera.spec"
    script_path = REPO_ROOT / "packaging" / "build_onefolder.py"
    readme_path = REPO_ROOT / "packaging" / "README.md"

    assert spec_path.is_file()
    assert not (REPO_ROOT / "packaging" / "pyfiji.spec").exists()
    assert script_path.is_file()
    assert readme_path.is_file()

    spec_text = spec_path.read_text(encoding="utf-8")
    tree = ast.parse(spec_text, filename=str(spec_path))

    call_names = {
        node.func.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
    }
    assert {"Analysis", "PYZ", "EXE", "COLLECT"}.issubset(call_names)
    assert "PySide6.QtWebEngineCore" in spec_text
    assert "PySide6.QtWebEngineWidgets" in spec_text
    assert "pyfiji/licenses" in spec_text
    assert "exclude_binaries=True" in spec_text
    assert "console=True" in spec_text

    build_onefolder = _load_build_onefolder()
    assert "OFL-1.1.txt" in build_onefolder.REQUIRED_LICENSE_FILES
    assert "lif-gpl" in build_onefolder.REQUIRED_WHEEL_EXTRAS
    assert "PrintSupport" in build_onefolder.REQUIRED_QT_MODULES
    assert build_onefolder.check_prerequisites(require_pyinstaller=False) == []

    proc = subprocess.run(
        [sys.executable, str(script_path), "--check"],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r} stderr={proc.stderr!r}"


def test_verify_wheel_synthetic_valid_and_invalid(tmp_path: pathlib.Path) -> None:
    build_onefolder = _load_build_onefolder()

    valid_whl = _make_synthetic_wheel(tmp_path / "fijera-0.7.0-py3-none-any.whl")
    assert build_onefolder.verify_wheel(valid_whl) == []

    missing_ofl = _make_synthetic_wheel(
        tmp_path / "fijera-missing-ofl.whl",
        omit={"pyfiji/licenses/OFL-1.1.txt"},
    )
    ofl_errors = build_onefolder.verify_wheel(missing_ofl)
    assert any("OFL-1.1.txt" in err for err in ofl_errors), ofl_errors

    bad_version = _make_synthetic_wheel(
        tmp_path / "fijera-0.1.0-py3-none-any.whl",
        version="0.1.0",
    )
    ver_errors = build_onefolder.verify_wheel(bad_version)
    assert any("0.1.0" in err and "0.7.0" in err for err in ver_errors), ver_errors


def test_verify_wheel_synthetic_negative_cases(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    assert mod.verify_wheel(_make_synthetic_wheel(tmp_path / "ok.whl"), expected_version="0.7.0") == []

    for entry in (
        "fijera/_alias.py", "pyfiji/__main__.py", "pyfiji/api.py",
        "fijera/py.typed", "pyfiji/py.typed", "ij/py.typed",
        "pyfiji/ij1/IJ_Props.txt", "pyfiji/ij1/dicom_dictionary.txt",
        "pyfiji/ij1/font_advances.txt",
        "pyfiji/licenses/PSF-2.0.txt", "pyfiji/licenses/FDLIBM.txt",
    ):
        whl = _make_synthetic_wheel(
            tmp_path / f"no_{entry.replace('/', '_')}.whl", omit={entry}
        )
        errs = mod.verify_wheel(whl, expected_version="0.7.0")
        assert errs == [f"wheel missing required entry: {entry}"], errs

    # fijera.api is alias-forwarded, so the wheel must not need a real fijera/api.py.
    assert "fijera/api.py" not in mod.REQUIRED_WHEEL_ENTRIES

    wrong_name = _make_synthetic_wheel(tmp_path / "wrong_name.whl", name="pyfiji")
    errs = mod.verify_wheel(wrong_name, expected_version="0.7.0")
    assert len(errs) == 1 and "Name='pyfiji'" in errs[0], errs

    no_ep = _make_synthetic_wheel(
        tmp_path / "no_ep.whl", omit={"fijera-0.7.0.dist-info/entry_points.txt"}
    )
    errs = mod.verify_wheel(no_ep, expected_version="0.7.0")
    assert errs == ["wheel missing fijera-0.7.0.dist-info/entry_points.txt"], errs

    napari_ep = "\n[napari.manifest]\nfijera = pyfiji.ext:napari.yaml\n"
    for label, text, expect in (
        ("no_section", "[gui_scripts]\nfijera = fijera.__main__:main\n" + napari_ep, "no [console_scripts]"),
        ("no_pyfiji", "[console_scripts]\nfijera = fijera.__main__:main\n" + napari_ep, "missing pyfiji"),
        (
            "wrong_target",
            "[console_scripts]\nfijera = fijera.cli:run\npyfiji = pyfiji.__main__:main\n" + napari_ep,
            "fijera = 'fijera.cli:run'",
        ),
    ):
        whl = _make_synthetic_wheel(tmp_path / f"{label}.whl", entry_points=text)
        errs = mod.verify_wheel(whl, expected_version="0.7.0")
        assert len(errs) == 1 and expect in errs[0], (label, errs)

    no_license = _make_synthetic_wheel(
        tmp_path / "no_license.whl", omit={"fijera-0.7.0.dist-info/licenses/LICENSE"}
    )
    errs = mod.verify_wheel(no_license, expected_version="0.7.0")
    assert len(errs) == 1 and "LICENSE" in errs[0], errs

    # The older dist-info/LICENSE location is accepted too.
    legacy = tmp_path / "legacy.whl"
    _make_synthetic_wheel(legacy, omit={"fijera-0.7.0.dist-info/licenses/LICENSE"})
    with zipfile.ZipFile(legacy, "a") as zf:
        zf.writestr("fijera-0.7.0.dist-info/LICENSE", "MIT License\n")
    assert mod.verify_wheel(legacy, expected_version="0.7.0") == []


@pytest.mark.parametrize(
    ("old_requirement", "replacement", "expected"),
    [
        (
            "numpy>=1.24",
            "numpy>=1.24; extra == 'fast'",
            "missing unconditional Requires-Dist: numpy",
        ),
        (
            WHEEL_REQUIREMENTS[-1],
            "PySide6-Essentials>=6.5",
            "has non-extra Requires-Dist: PySide6-Essentials>=6.5",
        ),
        (
            WHEEL_REQUIREMENTS[-1],
            "PySide6>=6.5; sys_platform == 'linux'",
            "has non-extra Requires-Dist: PySide6>=6.5",
        ),
        (
            WHEEL_REQUIREMENTS[-1],
            "PySide6-Essentials>=6.5; extra == 'gui' or python_version >= '3.10'",
            "has non-extra Requires-Dist: PySide6-Essentials>=6.5",
        ),
    ],
)
def test_verify_wheel_requires_headless_dependency_metadata(
    tmp_path: pathlib.Path, old_requirement: str, replacement: str, expected: str
) -> None:
    requirements = tuple(
        replacement if req == old_requirement else req for req in WHEEL_REQUIREMENTS
    )
    wheel = _make_synthetic_wheel(tmp_path / "dependencies.whl", requirements=requirements)
    (error,) = _load_build_onefolder().verify_wheel(wheel, expected_version="0.7.0")
    assert expected in error


def _make_bundle(root: pathlib.Path, internal: bool) -> pathlib.Path:
    bundle = root / "fijera"
    data = bundle / "_internal" if internal else bundle
    licenses = data / "pyfiji" / "licenses"
    licenses.mkdir(parents=True)
    for name in NOTICES:
        (licenses / name).write_text(name, encoding="utf-8")
    for name in (
        "Qt6Core.dll", "Qt6Gui.dll", "Qt6Widgets.dll", "Qt6PrintSupport.dll",
        "LICENSE", "pyfiji/CITATION.cff",
    ):
        (data / name).touch()
    (bundle / "fijera.exe").touch()
    return licenses


@pytest.mark.parametrize("internal", [True, False])
def test_source_manifest_tracks_each_bundled_version_and_offer(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, internal: bool,
) -> None:
    mod = _load_build_onefolder()
    licenses = _make_bundle(tmp_path, internal)
    manifest = licenses / "LGPL-SOURCE-MANIFEST.txt"
    (error,) = mod.verify_bundle(tmp_path, platform="win32")
    assert manifest.name in error

    # Deliberately different versions catch reuse of one distribution's version for all three.
    versions = {"PySide6-Essentials": "6.8.2.1", "shiboken6": "6.8.2"}
    monkeypatch.setattr(importlib.metadata, "version", versions.__getitem__)
    qt = SimpleNamespace(QtCore=SimpleNamespace(__version__="6.8.1"))
    monkeypatch.setitem(sys.modules, "PySide6", qt)
    assert mod.write_lgpl_source_manifest(tmp_path / "fijera") == manifest
    assert mod.verify_bundle(tmp_path, platform="win32") == []
    text = manifest.read_text(encoding="utf-8")
    assert b"\r\n" not in manifest.read_bytes()
    assert "PySide6-Essentials 6.8.2.1" in text and "shiboken6 6.8.2" in text
    assert "Qt6 6.8.1" in text and f"CPython {sys.version}" in text
    assert "PySide6-6.8.2.1-src/pyside-setup-everywhere-src-6.8.2.1.tar.xz" in text
    assert "PySide6-6.8.2-src/pyside-setup-everywhere-src-6.8.2.tar.xz" in text
    assert "qt/6.8/6.8.1/single/qt-everywhere-src-6.8.1.tar.xz" in text
    assert "LGPLv3 §4(d)" in text and "written offer" in text.lower()
    assert "at least 3 years" in text and "Corresponding Source" in text
    for invalid in (
        "", " \n", "PySide6 shiboken6 Qt https://example.org",
        text.replace("PySide6", "binding"), text.replace("shiboken6", "binding"),
        text.replace("Qt6 ", "toolkit "), text.replace("https://", "http://"),
        text.replace("qt-everywhere-src-6.8.1", "qt-everywhere-src-6.7.0"),
        text.replace("LGPLv3", "license"), text.replace("3 years", "1 day"),
        text.replace("Corresponding Source", "binaries"),
    ):
        manifest.write_text(invalid, encoding="utf-8")
        (error,) = mod.verify_bundle(tmp_path, platform="win32")
        assert manifest.name in error

    # The two bindings normally use the same source archive. One good link
    # must not hide a broken link in the other component's entry.
    versions["shiboken6"] = versions["PySide6-Essentials"]
    mod.write_lgpl_source_manifest(tmp_path / "fijera")
    text = manifest.read_text(encoding="utf-8")
    manifest.write_text(text.replace("https://", "http://", 1), encoding="utf-8")
    (error,) = mod.verify_bundle(tmp_path, platform="win32")
    assert "PySide6-Essentials" in error


def test_verify_sdist_requires_notices_and_excludes_staging_test(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    archive = tmp_path / "fijera-test.tar.gz"

    def check(*, missing=None, staging=None):
        with tarfile.open(archive, "w:gz") as tar:
            for name in NOTICES:
                directory = "elsewhere" if name == missing else "licenses"
                tar.add(REPO_ROOT / "licenses" / name, f"fijera-test/{directory}/{name}")
            if staging:
                tar.addfile(tarfile.TarInfo(staging))
        return mod.verify_sdist(archive)

    assert check() == []
    for name in NOTICES:
        assert check(missing=name) == [f"sdist missing required entry: licenses/{name}"]
    for prefix in ("fijera-test/", ""):
        staging = prefix + "tests/test_website_staging.py"
        assert f"sdist contains excluded entry: {staging}" in check(staging=staging)


def test_sdist_notices_must_belong_to_the_same_distribution(tmp_path: pathlib.Path) -> None:
    archive = tmp_path / "fijera-test.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for name in NOTICES:
            root = "other" if name == "FDLIBM.txt" else "fijera-test"
            tar.add(REPO_ROOT / "licenses" / name, f"{root}/licenses/{name}")
    errors = _load_build_onefolder().verify_sdist(archive)
    assert "sdist missing required entry: licenses/FDLIBM.txt" in errors


def test_release_check_default_contract_and_isolated_probe(tmp_path: pathlib.Path) -> None:
    spec = importlib.util.spec_from_file_location(
        "_test_release_check", REPO_ROOT / "packaging" / "release_check.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    discovered = mod.discover_display_free_modules()
    assert mod.PUBLIC_DISPLAY_FREE_MODULES == discovered
    assert len(mod.PUBLIC_DISPLAY_FREE_MODULES) >= 48
    assert "pyfiji.bench_core" in mod.PUBLIC_DISPLAY_FREE_MODULES
    ext_on_disk = {
        f"pyfiji.ext.{p.stem}"
        for p in (REPO_ROOT / "src" / "pyfiji" / "ext").glob("*.py")
        if p.stem != "__init__" and not p.stem.startswith("_")
    }
    assert ext_on_disk <= set(mod.PUBLIC_DISPLAY_FREE_MODULES)
    summary, errors = mod.run_release_checks()
    assert len(summary) == 6, summary
    assert errors == [], errors

    # Cleared PYTHONPATH, run from a non-checkout temp dir.
    saved = os.environ.get("PYTHONPATH")
    os.environ["PYTHONPATH"] = str(REPO_ROOT / "src")
    try:
        assert "PYTHONPATH" not in mod._subprocess_env(clear_pythonpath=True)
        assert mod._subprocess_env()["PYTHONPATH"].split(os.pathsep)[0] == str(REPO_ROOT / "src")
        proc = mod.run_isolated_probe(
            "import os; print(os.environ.get('PYTHONPATH')); print(os.getcwd())",
            cwd=tmp_path,
        )
    finally:
        if saved is None:
            os.environ.pop("PYTHONPATH", None)
        else:
            os.environ["PYTHONPATH"] = saved
    assert proc.returncode == 0, proc.stderr
    lines = proc.stdout.splitlines()
    assert lines[0] == "None"
    assert pathlib.Path(lines[1]).resolve() == tmp_path.resolve()

    # An unimportable module fails the installed-artifact probe cleanly (no source leakage).
    errs = mod.check_display_free_imports(("_no_such_fijera_module",), cwd=tmp_path)
    assert len(errs) == 1 and "display-free import probe failed" in errs[0], errs


def test_cli_version_flag_and_batch_eval_headless() -> None:
    env = _worktree_env()

    combos = [
        (mod_name, flag, expected)
        for mod_name, expected in (("fijera", "Fijera 0.7.0"), ("pyfiji", "PyFiji 0.7.0"))
        for flag in ("--version", "-V")
    ]
    no_qt_code = (
        "import sys; from fijera.__main__ import main\n"
        "try:\n"
        "    main(['--version'])\n"
        "except SystemExit as exc:\n"
        "    assert exc.code == 0, exc.code\n"
        "qt = [m for m in sys.modules if m.startswith('PySide6')]\n"
        "assert qt == [], qt\n"
    )
    argvs = [[sys.executable, "-m", m, f] for m, f, _ in combos]
    argvs.append([sys.executable, "-c", no_qt_code])
    argvs.append([sys.executable, "-m", "fijera", "--no-prefs", "--batch", "--eval", "print(1+2);"])
    results = _run_concurrently(argvs, env, 30)

    for (mod_name, flag, expected), proc in zip(combos, results[: len(combos)], strict=True):
        assert proc.returncode == 0, f"mod={mod_name} flag={flag} stderr={proc.stderr!r}"
        assert proc.stdout.strip() == expected

    no_qt_probe, batch_eval = results[len(combos)], results[len(combos) + 1]
    assert no_qt_probe.returncode == 0, no_qt_probe.stderr
    assert no_qt_probe.stdout.strip() == "Fijera 0.7.0"
    assert batch_eval.returncode == 0, batch_eval.stderr
    assert batch_eval.stdout.strip() == "3"


def test_release_check_script(tmp_path: pathlib.Path) -> None:
    release_check = REPO_ROOT / "packaging" / "release_check.py"
    assert release_check.is_file()
    env = _worktree_env()

    valid_whl = _make_synthetic_wheel(tmp_path / "fijera-0.7.0-py3-none-any.whl")
    bad_whl = _make_synthetic_wheel(
        tmp_path / "fijera-missing-ofl.whl",
        omit={"pyfiji/licenses/OFL-1.1.txt"},
    )
    proc, proc_whl, proc_bad = _run_concurrently(
        [
            [sys.executable, str(release_check)],
            [sys.executable, str(release_check), "--wheel", str(valid_whl)],
            [sys.executable, str(release_check), "--wheel", str(bad_whl)],
        ],
        env,
        60,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    assert "Release check PASSED" in proc.stdout
    assert proc_whl.returncode == 0, f"stdout={proc_whl.stdout!r}\nstderr={proc_whl.stderr!r}"
    assert "[PASS] wheel:" in proc_whl.stdout
    assert proc_bad.returncode != 0
    assert "OFL-1.1.txt" in (proc_bad.stdout + proc_bad.stderr)


def test_hatchling_wheel_contents(tmp_path: pathlib.Path) -> None:
    hatchling_build = pytest.importorskip("hatchling.build")
    build_onefolder = _load_build_onefolder()

    old_cwd = os.getcwd()
    try:
        os.chdir(REPO_ROOT)
        wheel_name = hatchling_build.build_wheel(str(tmp_path))
    finally:
        os.chdir(old_cwd)

    wheel_path = tmp_path / wheel_name
    assert wheel_path.is_file()
    assert build_onefolder.verify_wheel(wheel_path) == []
    version = _load_pyproject()["project"]["version"]
    assert build_onefolder.verify_wheel(wheel_path, expected_version=version) == []
    assert build_onefolder.verify_wheel(wheel_path, expected_version="9.9.9") != []

    with zipfile.ZipFile(wheel_path) as zf:
        names = set(zf.namelist())

    assert wheel_path.name.startswith("fijera-")
    assert "fijera/__init__.py" in names
    assert "fijera/__main__.py" in names
    assert "fijera/_alias.py" in names
    assert "pyfiji/__init__.py" in names
    assert "pyfiji/__main__.py" in names
    assert "pyfiji/api.py" in names
    assert "ij/__init__.py" in names
    assert "pyfiji/licenses/LGPL-3.0.txt" in names
    assert "pyfiji/licenses/GPL-3.0.txt" in names
    assert "pyfiji/licenses/NOTICE.md" in names
    assert "pyfiji/licenses/OFL-1.1.txt" in names
    assert "pyfiji/licenses/PSF-2.0.txt" in names
    assert "pyfiji/licenses/FDLIBM.txt" in names
    assert any(
        n.endswith(".dist-info/licenses/LICENSE") or n.endswith(".dist-info/LICENSE")
        for n in names
    ), f"LICENSE metadata missing from wheel entries: {sorted(n for n in names if 'LICENSE' in n)}"
