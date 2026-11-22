# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller one-folder spec for PyFiji.

ADR 0004 requires a one-folder (COLLECT) distribution so the Qt/PySide6 shared
libraries remain separate replaceable files under LGPLv3 section 4(d)(1).
Never convert this spec to a one-file bundle.
"""
import os
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

_SRC_DIR = os.path.abspath(os.path.join(SPECPATH, "..", "src"))
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

datas = [
    ("../licenses", "pyfiji/licenses"),
    ("../LICENSE", "."),
    *collect_data_files("pyfiji"),
    *collect_data_files("ij"),
]

hiddenimports = (
    collect_submodules("pyfiji")
    + collect_submodules("ij")
)

a = Analysis(
    ["../src/pyfiji/__main__.py"],
    pathex=["../src"],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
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
    name="pyfiji",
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
    name="pyfiji",
)
