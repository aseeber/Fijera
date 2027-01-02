"""Build or validate the Fijera PyInstaller one-folder distribution (Windows, Linux, macOS).

    python packaging/build_onefolder.py --check   # validate spec and paths (no PyInstaller required)
    python packaging/build_onefolder.py           # build dist/fijera/fijera(.exe) via PyInstaller

One-folder (COLLECT) packaging keeps the Qt/PySide6 shared libraries as separate
replaceable files as required by LGPLv3 section 4(d)(1) (see docs/adr/0004-lgpl-compliance.md).
"""
from __future__ import annotations

import argparse
import ast
import configparser
import email.parser
import importlib.metadata
import importlib.util
import pathlib
import re
import subprocess
import sys
import tarfile
import zipfile
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGING_DIR = REPO_ROOT / "packaging"
SPEC_PATH = PACKAGING_DIR / "fijera.spec"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
LICENSE_PATH = REPO_ROOT / "LICENSE"
CITATION_PATH = REPO_ROOT / "CITATION.cff"
LICENSES_DIR = REPO_ROOT / "licenses"
REQUIRED_LICENSE_FILES = (
    "GPL-3.0.txt", "LGPL-3.0.txt", "NOTICE.md", "OFL-1.1.txt", "PSF-2.0.txt", "FDLIBM.txt",
)
REQUIRED_QT_MODULES = ("Core", "Gui", "Widgets", "PrintSupport")
#: Third-party distributions frozen into the bundle whose licences — BSD-3-Clause,
#: MIT-CMU, MIT, and the notices of native libraries vendored into their wheels —
#: require the notice to travel with a binary redistribution. `fijera.spec` copies
#: each one's ``.dist-info`` (which holds its licence files) with ``copy_metadata``,
#: and `find_missing_dependency_licenses` checks that they arrived. Qt is covered
#: separately by ``licenses/`` (ADR 0004).
BUNDLED_DISTRIBUTIONS = ("numpy", "pillow", "tifffile", "simplejpeg")
#: Optional native-codec distribution: the `fijera[codecs]` extra. A bundle built without it
#: holds no `imagecodecs` files and is not failed for lacking its notice; a bundle that does
#: carry `imagecodecs` must also carry its `.dist-info` licence files (`fijera.spec` copies them).
OPTIONAL_BUNDLED_DISTRIBUTIONS = ("imagecodecs",)
_LICENCE_FILE = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE)", re.IGNORECASE)
_IMAGECODECS_ARTIFACT = re.compile(r"^(lib)?_?imagecodecs", re.IGNORECASE)
#: `[console_scripts]` the wheel must declare (pyproject.toml `[project.scripts]`).
REQUIRED_CONSOLE_SCRIPTS = {
    "fijera": "fijera.__main__:main",
    "pyfiji": "pyfiji.__main__:main",
}
#: `[napari.manifest]` entry points the wheel must declare (`pyproject.toml`).
REQUIRED_NAPARI_MANIFEST = {
    "fijera": "pyfiji.ext:napari.yaml",
}
# `fijera.api` is alias-forwarded through `fijera/_alias.py`, so it is not a wheel entry.
REQUIRED_WHEEL_ENTRIES = (
    "fijera/__init__.py",
    "fijera/__main__.py",
    "fijera/_alias.py",
    "fijera/py.typed",
    "pyfiji/__init__.py",
    "pyfiji/__main__.py",
    "pyfiji/api.py",
    "pyfiji/py.typed",
    "pyfiji/CITATION.cff",
    "pyfiji/ext/napari.yaml",
    "pyfiji/ij1/IJ_Props.txt",
    "pyfiji/ij1/dicom_dictionary.txt",
    "pyfiji/ij1/font_advances.txt",
    "pyfiji/ij1/glyph_ink.txt",
    "pyfiji/ij1/glyph_pixels.txt",
    "pyfiji/ij1/glyph_pixels_grey.txt",
    "pyfiji/ij1/glyph_rotated_grey.txt",
    "pyfiji/ij1/glyph_serif.txt",
    "pyfiji/ij1/text_blend.txt",
    "ij/__init__.py",
    "ij/py.typed",
    *(f"pyfiji/licenses/{fname}" for fname in REQUIRED_LICENSE_FILES),
)
REQUIRED_WHEEL_EXTRAS = (
    "gui", "codecs", "fast", "science", "formats", "lif-gpl", "all", "dev", "docs", "packaging",
)
REQUIRED_SRC_PATHS = (
    REPO_ROOT / "src" / "fijera" / "__init__.py",
    REPO_ROOT / "src" / "fijera" / "__main__.py",
    REPO_ROOT / "src" / "fijera" / "_alias.py",
    REPO_ROOT / "src" / "pyfiji" / "__main__.py",
    REPO_ROOT / "src" / "pyfiji" / "__init__.py",
    REPO_ROOT / "src" / "pyfiji" / "api.py",
    REPO_ROOT / "src" / "pyfiji" / "ext" / "napari.yaml",
    REPO_ROOT / "src" / "ij" / "__init__.py",
)


def _call_names(tree: ast.AST) -> set[str]:
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            names.add(node.func.id)
    return names


def _has_keyword_bool(tree: ast.AST, func_name: str, kw_name: str, expected: bool) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id != func_name:
                continue
            for kw in node.keywords:
                if kw.arg == kw_name and isinstance(kw.value, ast.Constant):
                    if kw.value.value is expected:
                        return True
    return False


def check_prerequisites(*, require_pyinstaller: bool) -> list[str]:
    """Return a list of prerequisite problems (empty means valid)."""
    errors: list[str] = []

    if not PYPROJECT_PATH.is_file():
        errors.append(f"missing {PYPROJECT_PATH.relative_to(REPO_ROOT).as_posix()}")

    if not LICENSE_PATH.is_file():
        errors.append(f"missing {LICENSE_PATH.relative_to(REPO_ROOT).as_posix()}")

    if not CITATION_PATH.is_file():
        errors.append(f"missing {CITATION_PATH.relative_to(REPO_ROOT).as_posix()}")

    if not LICENSES_DIR.is_dir():
        errors.append("missing licenses/ directory")
    else:
        for fname in REQUIRED_LICENSE_FILES:
            if not (LICENSES_DIR / fname).is_file():
                errors.append(f"missing licenses/{fname}")

    for path in REQUIRED_SRC_PATHS:
        if not path.is_file():
            errors.append(f"missing {path.relative_to(REPO_ROOT).as_posix()}")

    if not SPEC_PATH.is_file():
        errors.append(f"missing {SPEC_PATH.relative_to(REPO_ROOT).as_posix()}")
    else:
        try:
            spec_text = SPEC_PATH.read_text(encoding="utf-8")
            tree = ast.parse(spec_text, filename=str(SPEC_PATH))
        except (OSError, SyntaxError) as exc:
            errors.append(f"invalid spec syntax in {SPEC_PATH.name}: {exc}")
        else:
            calls = _call_names(tree)
            for required_call in ("Analysis", "PYZ", "EXE", "COLLECT"):
                if required_call not in calls:
                    errors.append(f"{SPEC_PATH.name} does not call {required_call}(...)")
            if not _has_keyword_bool(tree, "EXE", "exclude_binaries", True):
                errors.append(f"{SPEC_PATH.name} EXE() must set exclude_binaries=True (one-folder)")
            if not _has_keyword_bool(tree, "EXE", "console", True):
                errors.append(f"{SPEC_PATH.name} EXE() must set console=True")
            if not _has_keyword_bool(tree, "EXE", "argv_emulation", False):
                errors.append(f"{SPEC_PATH.name} EXE() must set argv_emulation=False")

    if require_pyinstaller and importlib.util.find_spec("PyInstaller") is None:
        errors.append(
            "PyInstaller is not installed; install with `pip install -e \".[packaging]\"`"
        )

    return errors


def _normalize_platform(platform: str | None = None) -> str:
    """Normalize a ``sys.platform`` string to ``'win32'``, ``'linux'``, or ``'darwin'``."""
    plat = (sys.platform if platform is None else platform).lower()
    if plat.startswith("win") or plat in ("cygwin", "msys"):
        return "win32"
    if plat.startswith("darwin") or plat == "macos":
        return "darwin"
    if plat.startswith("linux"):
        return "linux"
    return plat


def executable_name(platform: str | None = None) -> str:
    """Return the platform-appropriate launcher filename (``'fijera.exe'`` or ``'fijera'``)."""
    return "fijera.exe" if _normalize_platform(platform) == "win32" else "fijera"


def _find_missing_qt_libraries(bundle_dir: pathlib.Path, norm_platform: str) -> list[str]:
    """Validate that replaceable Qt6 shared libraries exist under ``bundle_dir`` (LGPLv3 §4(d)(1))."""
    entries = list(bundle_dir.rglob("*"))
    file_names = [p.name for p in entries if p.is_file()]
    file_names_lower = {name.lower() for name in file_names}
    dir_names = {p.name for p in entries if p.is_dir()}

    errors: list[str] = []
    if norm_platform == "win32":
        for mod in REQUIRED_QT_MODULES:
            expected = f"Qt6{mod}.dll"
            if expected.lower() not in file_names_lower:
                errors.append(
                    f"missing replaceable Qt6 shared library ({expected}) for LGPLv3 §4(d)(1) "
                    f"under {bundle_dir}"
                )
    elif norm_platform == "linux":
        for mod in REQUIRED_QT_MODULES:
            prefix = f"libQt6{mod}.so"
            if not any(name == prefix or name.startswith(prefix + ".") for name in file_names):
                errors.append(
                    f"missing replaceable Qt6 shared library ({prefix}*) for LGPLv3 §4(d)(1) "
                    f"under {bundle_dir}"
                )
    elif norm_platform == "darwin":
        for mod in REQUIRED_QT_MODULES:
            fw_dir = f"Qt{mod}.framework"
            bin_name = f"Qt{mod}"
            dylib_prefix = f"libQt6{mod}"
            has_framework = fw_dir in dir_names
            has_bin = bin_name in file_names
            has_dylib = any(
                name.startswith(dylib_prefix) and name.endswith(".dylib")
                for name in file_names
            )
            if not (has_framework or has_bin or has_dylib):
                errors.append(
                    f"missing replaceable Qt6 shared library "
                    f"({bin_name} / {dylib_prefix}*.dylib / {fw_dir}) for LGPLv3 §4(d)(1) "
                    f"under {bundle_dir}"
                )
    else:
        errors.append(f"unsupported platform for Qt6 shared-library verification: {norm_platform!r}")
    return errors


def _bundle_licenses(bundle_dir: pathlib.Path) -> pathlib.Path | None:
    """Locate PyInstaller 6 data, older flat layouts, or a legacy licenses directory."""
    for relative in ("_internal/pyfiji/licenses", "pyfiji/licenses", "licenses"):
        directory = bundle_dir / relative
        if directory.is_dir():
            return directory
    return None


_SOURCE_MANIFEST = "LGPL-SOURCE-MANIFEST.txt"
_SOURCE_OFFER = """Written offer under LGPLv3 §4(d)
For at least 3 years after distribution of this bundle, anyone holding a copy
may obtain the complete Corresponding Source for the bundled Qt, PySide6 and
shiboken6 libraries, including build scripts and any modifications, by free
download. Request it at https://github.com/aseeber/Fijera/issues and include
the versions above. See NOTICE.md for shared library replacement instructions.
"""


def _source_url(component: str, version: str) -> str:
    if component == "CPython":
        return f"https://github.com/python/cpython/tree/v{version}"
    releases = "https://download.qt.io/official_releases"
    if component == "Qt6":
        series = ".".join(version.split(".")[:2])
        return f"{releases}/qt/{series}/{version}/single/qt-everywhere-src-{version}.tar.xz"
    # PySide and Shiboken are built from the same upstream project.
    return (
        f"{releases}/QtForPython/pyside6/PySide6-{version}-src/"
        f"pyside-setup-everywhere-src-{version}.tar.xz"
    )


def source_manifest_text(pyside: str, shiboken: str, qt: str) -> str:
    """Record each component's release independently, including binding-only patches."""
    versions = (
        ("PySide6-Essentials", pyside),
        ("shiboken6", shiboken),
        ("Qt6", qt),
        ("CPython", sys.version),
    )
    lines = ["Fijera standalone bundle sources", ""]
    for component, version in versions:
        lines.append(f"{component} {version}")
        lines.append(_source_url(component, version.split()[0]))
        lines.append("")
    return "\n".join([*lines, _SOURCE_OFFER])


def write_lgpl_source_manifest(bundle_dir: pathlib.Path) -> pathlib.Path:
    """Use the same Python environment that ran PyInstaller, only after a build."""
    directory = _bundle_licenses(bundle_dir)
    if directory is None:
        raise FileNotFoundError(f"missing bundled licenses/ directory under {bundle_dir}")

    from PySide6 import QtCore

    text = source_manifest_text(
        importlib.metadata.version("PySide6-Essentials"),
        importlib.metadata.version("shiboken6"),
        str(getattr(QtCore, "__version__", "")),
    )
    path = directory / _SOURCE_MANIFEST
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _manifest_errors(path: pathlib.Path) -> list[str]:
    """Validate the recorded versions against their URLs, even on a different host."""
    if not path.is_file():
        return [f"missing bundled notice: {path}"]
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        return [f"cannot read {path}: {exc}"]
    for component in ("PySide6-Essentials", "shiboken6", "Qt6", "CPython"):
        # sys.version includes build details after the CPython release number.
        match = re.search(rf"^{component} (\d+\.\d+\.\d+\S*)(?: .*)?\n(\S+)$", text, re.MULTILINE)
        if not match or match[2] != _source_url(component, match[1]):
            return [f"invalid {path}: missing {component} version or matching source URL"]
    if " ".join(_SOURCE_OFFER.split()) not in " ".join(text.split()):
        return [f"invalid {path}: missing LGPLv3 written offer for Corresponding Source"]
    return []


def verify_bundle(dist_root: pathlib.Path, platform: str | None = None) -> list[str]:
    """Verify the produced one-folder bundle structure under ``dist_root/fijera``."""
    errors: list[str] = []
    bundle_dir = pathlib.Path(dist_root) / "fijera"
    if not bundle_dir.is_dir():
        return [f"missing output folder: {bundle_dir}"]

    norm_platform = _normalize_platform(platform)
    exe_name = executable_name(norm_platform)
    exe_path = bundle_dir / exe_name
    if not exe_path.is_file():
        errors.append(f"missing launcher executable: {exe_path}")

    errors.extend(_find_missing_qt_libraries(bundle_dir, norm_platform))

    found_licenses = _bundle_licenses(bundle_dir)
    if found_licenses is None:
        errors.append(f"missing bundled licenses/ directory under {bundle_dir}")
    else:
        for fname in REQUIRED_LICENSE_FILES:
            if not (found_licenses / fname).is_file():
                errors.append(f"missing bundled notice: {found_licenses / fname}")
        errors.extend(_manifest_errors(found_licenses / _SOURCE_MANIFEST))

    top_license_candidates = (
        bundle_dir / "_internal" / "LICENSE",
        bundle_dir / "LICENSE",
    )
    if not any(p.is_file() for p in top_license_candidates):
        errors.append(f"missing bundled LICENSE under {bundle_dir}")

    citation_candidates = (
        bundle_dir / "_internal" / "pyfiji" / "CITATION.cff",
        bundle_dir / "pyfiji" / "CITATION.cff",
        bundle_dir / "_internal" / "CITATION.cff",
        bundle_dir / "CITATION.cff",
    )
    if not any(p.is_file() for p in citation_candidates):
        errors.append(f"missing bundled CITATION.cff under {bundle_dir}")

    return errors


def _normalized_distribution(name: str) -> str:
    return re.sub(r"[-_.]+", "_", name).lower()


def dependency_licence_files(
    bundle_dir: pathlib.Path,
    distributions: tuple[str, ...] = BUNDLED_DISTRIBUTIONS,
) -> dict[str, list[pathlib.Path] | None]:
    """For each of ``distributions``, the licence files its bundled ``.dist-info`` holds.

    ``None`` means no ``.dist-info`` for that distribution is in the bundle at all; an empty
    list means one is there but carries no licence file.
    """
    bundle_dir = pathlib.Path(bundle_dir)
    infos: dict[str, list[pathlib.Path]] = {}
    for root in (bundle_dir / "_internal", bundle_dir):
        if not root.is_dir():
            continue
        for info in root.glob("*.dist-info"):
            name = info.name[: -len(".dist-info")].rsplit("-", 1)[0]
            infos.setdefault(_normalized_distribution(name), []).append(info)
    found: dict[str, list[pathlib.Path] | None] = {}
    for dist in distributions:
        dist_infos = infos.get(_normalized_distribution(dist))
        found[dist] = None if not dist_infos else [
            f for info in dist_infos for f in sorted(info.rglob("*"))
            if f.is_file() and _LICENCE_FILE.match(f.name)
        ]
    return found


def bundle_has_imagecodecs(bundle_dir: pathlib.Path) -> bool:
    """True when the bundle holds any ``imagecodecs`` artifact (package dir, native lib, or dist-info)."""
    bundle_dir = pathlib.Path(bundle_dir)
    for root in (bundle_dir / "_internal", bundle_dir):
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if entry.is_dir():
                # `imagecodecs/` itself, or the `imagecodecs.libs/` a repaired wheel vendors.
                if _normalized_distribution(entry.name) in ("imagecodecs", "imagecodecs_libs"):
                    return True
                if entry.name.endswith(".dist-info"):
                    stem = entry.name[: -len(".dist-info")].rsplit("-", 1)[0]
                    if _normalized_distribution(stem) == "imagecodecs":
                        return True
            elif _IMAGECODECS_ARTIFACT.match(entry.name) and (
                entry.suffix.lower() in (".pyd", ".so", ".dylib") or ".so." in entry.name
            ):
                return True
    return False


def find_missing_dependency_licenses(bundle_dir: pathlib.Path) -> list[str]:
    """Each of ``BUNDLED_DISTRIBUTIONS`` must arrive with its ``.dist-info`` and a licence file.

    When the bundle carries ``imagecodecs`` (built with ``fijera[codecs]``), that distribution's
    notice is required too; a bundle without any ``imagecodecs`` file is not failed for it.
    """
    errors: list[str] = []
    distributions: tuple[str, ...] = BUNDLED_DISTRIBUTIONS
    if bundle_has_imagecodecs(bundle_dir):
        distributions = BUNDLED_DISTRIBUTIONS + OPTIONAL_BUNDLED_DISTRIBUTIONS
    for dist, files in dependency_licence_files(bundle_dir, distributions).items():
        if files is None:
            errors.append(f"missing {dist} licence notices: no {dist}-*.dist-info under {bundle_dir}")
        elif not files:
            errors.append(f"missing {dist} licence notices: its .dist-info under {bundle_dir} has no licence file")
    return errors


def _current_package_version() -> str:
    src_dir = str(REPO_ROOT / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    import pyfiji

    return pyfiji.__version__


def _entry_point_errors(text: str, entry_points: str) -> list[str]:
    """Check `[console_scripts]` and `[napari.manifest]` sections in `entry_points.txt`."""
    parser = configparser.ConfigParser(delimiters=("=",), interpolation=None)
    parser_any: Any = parser
    parser_any.optionxform = str  # entry-point names are case-sensitive
    try:
        parser.read_string(text)
    except configparser.Error as exc:
        return [f"{entry_points} is not parseable: {exc}"]
    errors: list[str] = []
    for section, required in (
        ("console_scripts", REQUIRED_CONSOLE_SCRIPTS),
        ("napari.manifest", REQUIRED_NAPARI_MANIFEST),
    ):
        if not parser.has_section(section):
            errors.append(f"{entry_points} has no [{section}] section")
            continue
        entries = parser[section]
        for key, target in required.items():
            found = entries.get(key)
            if found is None:
                errors.append(f"{entry_points} [{section}] missing {key} = {target}")
            elif found.strip() != target:
                errors.append(
                    f"{entry_points} [{section}] {key} = {found.strip()!r}, expected {target!r}"
                )
    return errors


def _console_script_errors(text: str, entry_points: str) -> list[str]:
    """Backwards-compatible alias for `_entry_point_errors`."""
    return _entry_point_errors(text, entry_points)


def _requires_extra(marker: str) -> bool:
    """Check that every branch of the generated Qt marker requires an extra."""
    try:
        expression = ast.parse(marker.strip(), mode="eval")
    except SyntaxError:
        return False

    def guarded(node: ast.AST) -> bool:
        match node:
            case ast.BoolOp(op=ast.And(), values=values):
                return any(guarded(value) for value in values)
            case ast.BoolOp(op=ast.Or(), values=values):
                return all(guarded(value) for value in values)
            case ast.Compare(
                left=ast.Name(id="extra"), ops=[ast.Eq()], comparators=[ast.Constant(value=str(extra))]
            ) | ast.Compare(
                left=ast.Constant(value=str(extra)), ops=[ast.Eq()], comparators=[ast.Name(id="extra")]
            ):
                return bool(extra)
            case _:
                return False

    return guarded(expression.body)


def verify_sdist(sdist_path: pathlib.Path) -> list[str]:
    """Check that the source archive includes notices and excludes local artifacts."""
    sdist = pathlib.Path(sdist_path)
    if not sdist.is_file():
        return [f"missing sdist file: {sdist}"]

    errors: list[str] = []
    notices: set[str] = set()
    root: str | None = None
    try:
        with tarfile.open(sdist, "r:gz") as archive:
            for member in archive:
                path = pathlib.PurePosixPath(member.name)
                if not path.parts:
                    continue
                # All notices must belong to the same distribution/version directory.
                if root is None:
                    root = path.parts[0]
                relative = path.parts[1:]
                if path.parts[0] != root:
                    errors.append(f"sdist entry outside {root}/: {member.name}")
                elif member.isfile() and relative[:-1] == ("licenses",):
                    notices.add(path.name)
                if (
                    (relative and relative[0] in {"build", "packages", "paper", "prototypes", "scripts", "website"})
                    or relative[:2] == ("docs", "agents")
                    or path.parts[-2:] == ("tests", "test_website_staging.py")
                    or {".scratch", ".codex", ".agents"}.intersection(path.parts)
                    or path.name in {"AGENTS.md", "hel1.tif"}
                    or path.match("smFRETAnalyzer*.jar")
                ):
                    errors.append(f"sdist contains excluded entry: {member.name}")
    except (tarfile.TarError, OSError, EOFError) as exc:
        return [f"invalid sdist archive {sdist}: {exc}"]
    for fname in REQUIRED_LICENSE_FILES:
        if fname not in notices:
            errors.append(f"sdist missing required entry: licenses/{fname}")
    return errors


def verify_wheel(
    wheel_path: pathlib.Path,
    *,
    expected_version: str | None = None,
) -> list[str]:
    """Verify a built `.whl` archive contains required packages, notices, and version metadata."""
    wheel = pathlib.Path(wheel_path)
    if not wheel.is_file():
        return [f"missing wheel file: {wheel}"]

    version = expected_version if expected_version is not None else _current_package_version()
    errors: list[str] = []

    try:
        with zipfile.ZipFile(wheel) as zf:
            names = set(zf.namelist())
            for entry in REQUIRED_WHEEL_ENTRIES:
                if entry not in names:
                    errors.append(f"wheel missing required entry: {entry}")

            metadata_entries = sorted(
                n for n in names if n.endswith(".dist-info/METADATA")
            )
            if not metadata_entries:
                errors.append("wheel missing *.dist-info/METADATA")
            else:
                meta_name = metadata_entries[0]
                dist_info = meta_name[: -len("METADATA")]
                meta_text = zf.read(meta_name).decode("utf-8", errors="replace")
                headers = email.parser.Parser().parsestr(meta_text, headersonly=True)
                found_version = headers.get("Version")
                if found_version is None:
                    errors.append(f"{meta_name} missing Version header")
                elif found_version.strip() != version:
                    errors.append(
                        f"{meta_name} Version={found_version.strip()!r} does not match expected {version!r}"
                    )
                found_name = headers.get("Name")
                if found_name is None or found_name.strip() != "fijera":
                    errors.append(f"{meta_name} Name={found_name!r} is not 'fijera'")
                extras = {e.strip().lower() for e in headers.get_all("Provides-Extra") or []}
                for extra in REQUIRED_WHEEL_EXTRAS:
                    if extra not in extras:
                        errors.append(f"{meta_name} missing Provides-Extra: {extra}")
                if (headers.get("Requires-Python") or "").strip() != ">=3.10":
                    errors.append(f"{meta_name} missing Requires-Python: >=3.10")

                required_names = set()
                core_names = set()
                for requirement in headers.get_all("Requires-Dist") or []:
                    specifier, separator, marker = requirement.partition(";")
                    match = re.match(r"[a-z0-9][a-z0-9_.-]*", specifier.strip().lower())
                    if match is None:
                        continue
                    name = re.sub(r"[-_.]+", "-", match[0])
                    required_names.add(name)
                    if not separator:
                        core_names.add(name)
                    if name in {"pyside6", "pyside6-essentials"} and not _requires_extra(marker):
                        errors.append(f"{meta_name} has non-extra Requires-Dist: {requirement}")
                for dependency in BUNDLED_DISTRIBUTIONS:
                    if dependency not in core_names:
                        errors.append(f"{meta_name} missing unconditional Requires-Dist: {dependency}")
                if "imagecodecs" not in required_names:
                    errors.append(f"{meta_name} missing Requires-Dist: imagecodecs")

                if not any(
                    f"{dist_info}{sub}" in names for sub in ("LICENSE", "licenses/LICENSE")
                ):
                    errors.append(f"wheel missing {dist_info}LICENSE or {dist_info}licenses/LICENSE")

                entry_points = f"{dist_info}entry_points.txt"
                if entry_points not in names:
                    errors.append(f"wheel missing {entry_points}")
                else:
                    errors.extend(
                        _entry_point_errors(
                            zf.read(entry_points).decode("utf-8", errors="replace"), entry_points
                        )
                    )
    except (zipfile.BadZipFile, OSError) as exc:
        return [f"invalid wheel zip archive {wheel}: {exc}"]

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate or build the Fijera PyInstaller one-folder bundle."
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="validate spec syntax and required paths without running PyInstaller",
    )
    parser.add_argument(
        "--distpath",
        type=pathlib.Path,
        default=REPO_ROOT / "dist",
        help="output directory for the one-folder bundle (default: dist/)",
    )
    parser.add_argument(
        "--workpath",
        type=pathlib.Path,
        default=REPO_ROOT / "build" / "pyinstaller",
        help="temporary build directory for PyInstaller (default: build/pyinstaller/)",
    )
    args = parser.parse_args(argv)

    errors = check_prerequisites(require_pyinstaller=not args.check)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    if args.check:
        print(f"OK: {SPEC_PATH.relative_to(REPO_ROOT).as_posix()} and packaging paths verified.")
        return 0

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(args.distpath),
        "--workpath",
        str(args.workpath),
        str(SPEC_PATH),
    ]
    result = subprocess.run(cmd, cwd=str(REPO_ROOT))
    if result.returncode != 0:
        return result.returncode

    try:
        write_lgpl_source_manifest(args.distpath / "fijera")
    except (OSError, ImportError) as exc:
        print(f"ERROR: cannot write {_SOURCE_MANIFEST}: {exc}", file=sys.stderr)
        return 1

    bundle_errors = verify_bundle(args.distpath)
    bundle_errors += find_missing_dependency_licenses(args.distpath / "fijera")
    if bundle_errors:
        for err in bundle_errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    for dist, files in dependency_licence_files(args.distpath / "fijera").items():
        print(f"licence notices for {dist}: " + ", ".join(f.name for f in files or []))
    print(f"OK: one-folder bundle built at {args.distpath / 'fijera'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
