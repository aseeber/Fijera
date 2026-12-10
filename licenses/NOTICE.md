# Third-Party Software Notices — Fijera (formerly PyFiji)

This file is the prominent notice required by **LGPLv3 section 4(a)**. See
[ADR 0004](../docs/adr/0004-lgpl-compliance.md) for why each item is here and
[`docs/wayfinder/pyside6-lgpl.md`](../docs/wayfinder/pyside6-lgpl.md) for the
evidence behind it. It must ship with every copy of Fijera (formerly PyFiji).

## Qt, via PySide6

**Fijera (formerly PyFiji) uses the Qt toolkit through the PySide6 Python bindings. Qt, PySide6 and
Shiboken are used under the GNU Lesser General Public License, version 3
(LGPLv3), and their use is covered by that licence.**

- Copyright © The Qt Company Ltd and other contributors.
- Components used: `PySide6-Essentials` and `shiboken6` — specifically the
  `QtCore`, `QtGui` and `QtWidgets` modules and the Qt libraries they load
  (`Qt6Core`, `Qt6Gui`, `Qt6Widgets`, plus the `qwindows` platform plugin).
  Fijera does **not** use `PySide6-Addons`.
- Upstream: <https://www.qt.io/> and <https://pyside.org/>
- Source: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

The full licence texts accompany this notice, as LGPLv3 section 4(b) requires
both of them:

- [`LGPL-3.0.txt`](LGPL-3.0.txt) — the GNU Lesser General Public License v3
- [`GPL-3.0.txt`](GPL-3.0.txt) — the GNU General Public License v3, which LGPLv3
  is written as a set of additional permissions on top of

### Your right to replace the Qt libraries

Fijera links Qt **dynamically**. The Qt libraries are distributed as separate
shared library files (`Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll` and the
matching binding modules), loaded by name at run time from the Fijera
installation.

You may replace any of them with your own build of the corresponding library,
provided it is interface-compatible with the version Fijera was built against,
and Fijera will run against your version. Nothing in Fijera's packaging prevents
this: replace the file in place and restart the application.

This is how Fijera satisfies LGPLv3 section 4(d)(1). **Fijera is therefore never
distributed as a single-file bundle with Qt frozen inside**, because that would
remove your ability to do this.

## Liberation Sans

**Fijera (formerly PyFiji) may bundle the Liberation Sans font, used under the SIL Open Font
License, version 1.1.**

- Copyright © Red Hat, Inc., with Liberation being a trademark of Red Hat.
- Why: Fijera's UI text is set in Arial, which cannot be redistributed.
  Liberation Sans is metric-compatible with Arial, so it substitutes without
  changing any layout dimension. See [ADR 0003](../docs/adr/0003-font-faces.md).
- Upstream: <https://github.com/liberationfonts/liberation-fonts>

The full SIL Open Font License v1.1 text accompanies this notice:

- [OFL-1.1.txt](OFL-1.1.txt) — the SIL Open Font License, Version 1.1 (26 February 2007)

## ImageJ 1.54p

Fijera (formerly PyFiji) reproduces ImageJ 1.x's appearance and behaviour, transcribed from **ImageJ
1.54p**. **ImageJ 1.54p is in the public domain** — developed at the US National
Institutes of Health by a federal employee, and so not subject to copyright under
17 U.S.C. §105. No licence obligation attaches, and this entry is recorded for
attribution only.

- Upstream: <https://github.com/imagej/ImageJ>

## Baseline runtime & bundled third-party Python dependencies

Every Fijera (formerly PyFiji) installation declares the core runtime dependencies in
[`pyproject.toml`](../pyproject.toml) (`PySide6-Essentials` / `shiboken6`, `numpy`,
`tifffile`, `Pillow`, and `simplejpeg`). When installed with `pip`, each distribution is
installed separately with its own licence metadata. Standalone one-folder distributions
built via [`packaging/fijera.spec`](../packaging/fijera.spec) and
[`packaging/build_onefolder.py`](../packaging/build_onefolder.py) bundle these runtime
libraries together with each wheel's `*.dist-info` licence files (and fail the build if
any required notice or licence file is missing):

| Component | Role | Licence | Upstream |
| --- | --- | --- | --- |
| `PySide6-Essentials` / `shiboken6` | Qt 6 GUI bindings (`QtCore`, `QtGui`, `QtWidgets`, `qwindows`) | **LGPLv3** (elected from `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`) | <https://pyside.org/> |
| Liberation Sans | Cross-platform Arial metric-compatible fallback font | **OFL-1.1** | <https://github.com/liberationfonts/liberation-fonts> |
| `numpy` | Core array storage and image buffer operations | **BSD-3-Clause**, with 0BSD, MIT, Zlib and CC0-1.0 for vendored code | <https://numpy.org/> |
| `tifffile` | TIFF / OME-TIFF decoding and encoding | **BSD-3-Clause** | <https://github.com/cgohlke/tifffile> |
| `Pillow` | PNG, GIF, JPEG, BMP, and WebP decoding/encoding | **MIT-CMU**, with the licences of the image libraries its wheels bundle | <https://python-pillow.github.io/> |
| `simplejpeg` | JPEG 4:4:0 non-fancy upsampling path (`libjpeg-turbo`) | **MIT** | <https://gitlab.com/jfolz/simplejpeg> |
| `imagecodecs` *(optional `[codecs]` extra)* | LZW-compressed TIFF support (bundled when installed at build time) | **BSD-3-Clause** | <https://github.com/cgohlke/imagecodecs> |
| ImageJ 1.54p | Reference source for Layer-A transcription | **Public Domain** (US NIH, 17 U.S.C. §105) | <https://github.com/imagej/ImageJ> |
