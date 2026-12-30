# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller one-folder spec for Fijera (Windows, Linux, macOS).

ADR 0004 requires a one-folder (COLLECT) distribution so the Qt/PySide6 shared
libraries (Qt6Core/Gui/Widgets/PrintSupport as .dll on Windows, libQt6*.so* on
Linux, and Qt*.framework or libQt6*.dylib on macOS) remain separate replaceable
files under LGPLv3 section 4(d)(1). Never convert this spec to a one-file bundle.

Cross-platform invariants enforced by ``packaging/build_onefolder.py --check``:
- ``COLLECT`` one-folder output (``dist/fijera/fijera.exe`` on Windows,
  ``dist/fijera/fijera`` on Linux and macOS)
- ``exclude_binaries=True`` on ``EXE``
- ``console=True`` so ``--batch`` and ``--version`` write cleanly to stdout on all OSes
- ``argv_emulation=False`` so macOS builds do not inject Carbon/AppKit argv shims
  that conflict with Qt6's event loop
"""
import importlib.util
import os
import sys

from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_submodules,
    copy_metadata,
)

_SRC_DIR = os.path.abspath(os.path.join(SPECPATH, "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

binaries = []

datas = [
    ("../licenses", "pyfiji/licenses"),
    ("../CITATION.cff", "pyfiji"),
    ("../LICENSE", "."),
    *collect_data_files("fijera"),
    *collect_data_files("pyfiji"),
    *collect_data_files("ij"),
]

# Third-party licence notices travel with the binary: each bundled library's
# .dist-info holds its licence files, including those of the native libraries
# vendored into its wheel. `build_onefolder.py` checks that they arrived.
sys.path.insert(0, SPECPATH)
from build_onefolder import BUNDLED_DISTRIBUTIONS  # noqa: E402

for _dist in BUNDLED_DISTRIBUTIONS:
    datas += copy_metadata(_dist)

hiddenimports = (
    collect_submodules("fijera")
    + collect_submodules("pyfiji")
    + collect_submodules("ij")
)

# When `imagecodecs` is installed in the build environment (`fijera[codecs]`),
# collect only the LZW + shared helper submodules (not all 50+ native codecs)
# plus its `.dist-info` licence metadata so the standalone one-folder bundle
# supports LZW-compressed TIFFs out of the box without multi-codec bloat.
_IMAGECODECS_LZW_SUBMODULES = (
    "imagecodecs",
    "imagecodecs.imagecodecs",
    "imagecodecs._imagecodecs",
    "imagecodecs._imcd",
    "imagecodecs._shared",
    "imagecodecs._shared_cython",
    "imagecodecs._lzw",
)
if importlib.util.find_spec("imagecodecs") is not None:
    datas += copy_metadata("imagecodecs")
    hiddenimports += [
        mod
        for mod in _IMAGECODECS_LZW_SUBMODULES
        if importlib.util.find_spec(mod) is not None
    ]

_QT_EXCLUDES = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtSql",
    "PySide6.QtNetwork",
    "PySide6.QtTest",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtDesigner",
    "PySide6.QtSvg",
    "PySide6.QtSvgWidgets",
    "PySide6.QtDBus",
    "PySide6.QtXml",
]

a = Analysis(
    ["../src/fijera/__main__.py"],
    pathex=["../src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_QT_EXCLUDES,
    noarchive=False,
    optimize=0,
)

# Strip unused Qt QML/translations/metatypes data and software-OpenGL fallback
# while preserving Qt6Core/Gui/Widgets/PrintSupport, platform/style plugins,
# replaceable one-folder shared libraries, and third-party notices (ADR 0004).
_PRUNED_QT_DIRS = frozenset({"qml", "translations", "metatypes"})
_PRUNED_QT_FILES = frozenset({"opengl32sw.dll"})


def _is_pruned_qt_entry(dest: str) -> bool:
    parts = [part.lower() for part in dest.replace("\\", "/").split("/") if part]
    if not parts:
        return False
    if parts[-1] in _PRUNED_QT_FILES:
        return True
    if parts[0] in ("fijera", "pyfiji", "ij") or any(
        part.endswith(".dist-info") for part in parts
    ):
        return False
    return any(part in _PRUNED_QT_DIRS for part in parts[:-1])


a.binaries[:] = [entry for entry in a.binaries if not _is_pruned_qt_entry(entry[0])]
a.datas[:] = [entry for entry in a.datas if not _is_pruned_qt_entry(entry[0])]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="fijera",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="fijera",
)
