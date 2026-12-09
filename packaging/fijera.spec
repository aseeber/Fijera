# -*- mode: python ; coding: utf-8 -*-
"""Cross-platform PyInstaller one-folder spec for Fijera (Windows, Linux, macOS).

ADR 0004 requires a one-folder (COLLECT) distribution so the Qt/PySide6 shared
libraries (Qt6Core/Gui/Widgets as .dll on Windows, libQt6*.so* on Linux, and
Qt*.framework or libQt6*.dylib on macOS) remain separate replaceable files under
LGPLv3 section 4(d)(1). Never convert this spec to a one-file bundle.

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
    collect_dynamic_libs,
    collect_submodules,
    copy_metadata,
)

_SRC_DIR = os.path.abspath(os.path.join(SPECPATH, "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

binaries = []

datas = [
    ("../licenses", "pyfiji/licenses"),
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
# collect its native extension modules, shared libraries, and data files so the
# standalone one-folder bundle supports LZW-compressed TIFFs out of the box.
if importlib.util.find_spec("imagecodecs") is not None:
    datas += collect_data_files("imagecodecs")
    datas += copy_metadata("imagecodecs")
    binaries += collect_dynamic_libs("imagecodecs")
    hiddenimports += collect_submodules("imagecodecs")

a = Analysis(
    ["../src/fijera/__main__.py"],
    pathex=["../src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
    ],
    noarchive=False,
    optimize=0,
)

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
