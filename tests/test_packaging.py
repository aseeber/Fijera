"""Packaging, licence, version, wheel, and PyInstaller one-folder verification tests."""
from __future__ import annotations

import ast
import os
import pathlib
import subprocess
import sys
import zipfile

import pytest

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_pyproject() -> dict:
    return tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_mit_license_file_and_third_party_notices() -> None:
    license_path = REPO_ROOT / "LICENSE"
    assert license_path.is_file(), "top-level LICENSE file is missing"
    raw = license_path.read_bytes()
    assert b"\r\n" not in raw, "LICENSE must use LF line endings"
    text = raw.decode("utf-8")
    assert "MIT License" in text
    assert "2026 PyFiji contributors" in text

    licenses_dir = REPO_ROOT / "licenses"
    for name in ("GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md"):
        assert (licenses_dir / name).is_file(), f"licenses/{name} must remain intact"


def test_pyproject_packaging_metadata() -> None:
    data = _load_pyproject()
    project = data["project"]
    assert project["name"] == "pyfiji"
    assert project["version"] == "0.1.0"
    assert project["license"] == {"file": "LICENSE"}
    assert project["scripts"]["pyfiji"] == "pyfiji.__main__:main"

    extras = project["optional-dependencies"]
    assert "packaging" in extras
    assert any("pyinstaller" in dep.lower() for dep in extras["packaging"])

    wheel = data["tool"]["hatch"]["build"]["targets"]["wheel"]
    assert wheel["packages"] == ["src/pyfiji", "src/ij"]
    assert wheel["force-include"]["licenses"] == "pyfiji/licenses"

    for pkg_dir in wheel["packages"]:
        assert (REPO_ROOT / pkg_dir / "__init__.py").is_file()


def test_version_bump_across_pyfiji_and_ij() -> None:
    import pyfiji
    from ij import IJ
    from pyfiji.ij1 import ij as ij1_ij

    assert pyfiji.__version__ == "0.1.0"
    assert ij1_ij.get_version() == "0.1.0/1.54p"
    assert IJ.getVersion() == "0.1.0/1.54p"


def test_pyinstaller_spec_and_build_script_check() -> None:
    spec_path = REPO_ROOT / "packaging" / "pyfiji.spec"
    script_path = REPO_ROOT / "packaging" / "build_onefolder.py"
    readme_path = REPO_ROOT / "packaging" / "README.md"

    assert spec_path.is_file()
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

    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    proc = subprocess.run(
        [sys.executable, str(script_path), "--check"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r} stderr={proc.stderr!r}"


def test_hatchling_wheel_contents(tmp_path: pathlib.Path) -> None:
    hatchling_build = pytest.importorskip("hatchling.build")

    old_cwd = os.getcwd()
    try:
        os.chdir(REPO_ROOT)
        wheel_name = hatchling_build.build_wheel(str(tmp_path))
    finally:
        os.chdir(old_cwd)

    wheel_path = tmp_path / wheel_name
    assert wheel_path.is_file()

    with zipfile.ZipFile(wheel_path) as zf:
        names = set(zf.namelist())

    assert "pyfiji/__init__.py" in names
    assert "ij/__init__.py" in names
    assert "pyfiji/licenses/LGPL-3.0.txt" in names
    assert "pyfiji/licenses/GPL-3.0.txt" in names
    assert "pyfiji/licenses/NOTICE.md" in names
    assert any(
        n.endswith(".dist-info/licenses/LICENSE") or n.endswith(".dist-info/LICENSE")
        for n in names
    ), f"LICENSE metadata missing from wheel entries: {sorted(n for n in names if 'LICENSE' in n)}"
