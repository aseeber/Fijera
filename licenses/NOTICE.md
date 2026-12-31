# Third-Party Software Notices — Fijera (formerly PyFiji)

This file is the prominent notice required by **LGPLv3 section 4(a)**. See
[ADR 0004](https://github.com/aseeber/Fijera/blob/main/docs/adr/0004-lgpl-compliance.md) for why each item is here and
[`docs/wayfinder/pyside6-lgpl.md`](https://github.com/aseeber/Fijera/blob/main/docs/wayfinder/pyside6-lgpl.md) for the
evidence behind it. It must ship with every copy of Fijera (formerly PyFiji).

## Qt, via PySide6

**Fijera (formerly PyFiji) uses the Qt toolkit through the PySide6 Python bindings. Qt, PySide6 and
Shiboken are used under the GNU Lesser General Public License, version 3
(LGPLv3), and their use is covered by that licence.**

- Copyright © The Qt Company Ltd and other contributors.
- Components used: `PySide6-Essentials` and `shiboken6` — specifically the
  `QtCore`, `QtGui`, `QtWidgets` and `QtPrintSupport` modules and the libraries
  they load (`Qt6Core`, `Qt6Gui`, `Qt6Widgets` and `Qt6PrintSupport`), plus
  the `qwindows` platform plugin on Windows.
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
shared library files loaded by name at run time. On Windows these include
`Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll`, `Qt6PrintSupport.dll`,
the matching binding modules and the `qwindows` platform plugin.

You may replace any of them with your own build of the corresponding library,
provided it is interface-compatible with the version Fijera was built against,
and Fijera will run against your version. Nothing in Fijera's packaging prevents
this: replace the file in place and restart the application.

This is how Fijera satisfies LGPLv3 section 4(d)(1). **Fijera is therefore never
distributed as a single-file bundle with Qt frozen inside**, because that would
remove your ability to do this.

### LGPLv3 Corresponding Source Offer

Each standalone one-folder distribution includes a generated
`LGPL-SOURCE-MANIFEST.txt` alongside this notice. It records the exact
`PySide6-Essentials`, `shiboken6`, Qt6 and CPython versions and links to
version-matched upstream sources. PySide6 and Shiboken share the Qt for
Python source tree. Their release versions can differ from Qt's.

- [Qt for Python source releases](https://download.qt.io/official_releases/QtForPython/pyside6/)
- [Qt source releases](https://download.qt.io/official_releases/qt/)
- [PySide and Shiboken source repository](https://code.qt.io/cgit/pyside/pyside-setup.git/)

In addition to the replaceable libraries under LGPLv3 §4(d)(1), the manifest
includes this written offer. For at least 3 years after distribution of each
bundle, anyone who has a copy may obtain the complete Corresponding Source
for the bundled LGPLv3 Qt, PySide6 and Shiboken libraries free of charge by
download. [Request source from the Fijera maintainers](https://github.com/aseeber/Fijera/issues)
and include the versions in the manifest. The offer also covers build scripts
and any modifications used to produce the distributed libraries.

## CPython

Standalone bundles include the CPython interpreter and runtime libraries
(including Python DLLs on Windows). The [Python Software Foundation License
Version 2](PSF-2.0.txt) accompanies them. See [CPython's licence and
history](https://docs.python.org/3/license.html) for additional notices.

## Sun Microsystems fdlibm

Fijera's `pyfiji.ij1.strict_math` implements the logarithm from
[`fdlibm/e_log.c`](https://netlib.org/fdlibm/e_log.c) for reproducible
Gaussian noise. The [Sun permission notice](FDLIBM.txt) follows.

```text
Copyright (C) 1993 by Sun Microsystems, Inc. All rights reserved.

Developed at SunSoft, a Sun Microsystems, Inc. business.
Permission to use, copy, modify, and distribute this
software is freely granted, provided that this notice
is preserved.
```

## Liberation Sans

**Fijera (formerly PyFiji) may bundle the Liberation Sans font, used under the SIL Open Font
License, version 1.1.**

- Copyright © Red Hat, Inc., with Liberation being a trademark of Red Hat.
- Why: Fijera's UI text is set in Arial, which cannot be redistributed.
  Liberation Sans is metric-compatible with Arial, so it substitutes without
  changing any layout dimension. See [ADR 0003](https://github.com/aseeber/Fijera/blob/main/docs/adr/0003-font-faces.md).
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

## Provenance & release governance

- **Pre-rendered Java2D glyph coverage tables:** `src/pyfiji/ij1/glyph_*.txt`
  store pre-measured Java2D raster coverage matrices and advance metrics for
  exact headless text rendering. No proprietary `.ttf` font files are
  redistributed; Liberation Sans (OFL-1.1) remains the bundled fallback font
  per [ADR 0003](https://github.com/aseeber/Fijera/blob/main/docs/adr/0003-font-faces.md).
- **Clean-room replacements and release sign-off:** The macro lexer
  (`java_stream_tokenizer.py`), `text_reader` tokenizer, and arrow stroke
  geometry were replaced with clean-room implementations on `main`, and the
  repository owner has completed pre-release governance sign-off for `v0.7.0`.

## Baseline runtime & bundled third-party Python dependencies

The core dependencies in [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml) are `numpy`,
`tifffile`, `Pillow` and `simplejpeg`. Desktop installs add Qt via
`PySide6-Essentials` and `shiboken6`. Leica `.lif` support requires the separate
GPLv3 `readlif` opt-in with `pip install "fijera[lif-gpl]"`. The `formats` and
`all` extras exclude it. When installed with `pip`, each distribution is
installed separately with its own licence metadata. Standalone one-folder distributions
built via [`packaging/fijera.spec`](https://github.com/aseeber/Fijera/blob/main/packaging/fijera.spec) and
[`packaging/build_onefolder.py`](https://github.com/aseeber/Fijera/blob/main/packaging/build_onefolder.py) bundle these runtime
libraries together with each wheel's `*.dist-info` licence files (and fail the build if
any required notice or licence file is missing):

| Component | Role | Licence | Upstream |
| --- | --- | --- | --- |
| `PySide6-Essentials` / `shiboken6` | `QtCore`, `QtGui`, `QtWidgets`, `QtPrintSupport` bindings for `Qt6Core`, `Qt6Gui`, `Qt6Widgets`, `Qt6PrintSupport`, plus `qwindows` on Windows | **LGPLv3** (elected from `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`) | <https://pyside.org/> |
| CPython | Standalone interpreter and runtime libraries | [PSF-2.0](PSF-2.0.txt) | <https://www.python.org/> |
| Sun Microsystems `fdlibm` | Logarithm in `strict_math` | [Sun permission notice](FDLIBM.txt) | <https://netlib.org/fdlibm/> |
| Liberation Sans | Cross-platform Arial metric-compatible fallback font | **OFL-1.1** | <https://github.com/liberationfonts/liberation-fonts> |
| `numpy` | Core array storage and image buffer operations | **BSD-3-Clause**, with 0BSD, MIT, Zlib and CC0-1.0 for vendored code | <https://numpy.org/> |
| `tifffile` | TIFF / OME-TIFF decoding and encoding | **BSD-3-Clause** | <https://github.com/cgohlke/tifffile> |
| `Pillow` | PNG, GIF, JPEG, BMP, and WebP decoding/encoding | **MIT-CMU**, with the licences of the image libraries its wheels bundle | <https://python-pillow.github.io/> |
| `simplejpeg` | JPEG 4:4:0 non-fancy upsampling path (`libjpeg-turbo`) | **MIT** | <https://gitlab.com/jfolz/simplejpeg> |
| `imagecodecs` *(optional `[codecs]` extra)* | LZW-compressed TIFF support (bundled when installed at build time) | **BSD-3-Clause** | <https://github.com/cgohlke/imagecodecs> |
| ImageJ 1.54p | Reference source for Layer-A transcription | **Public Domain** (US NIH, 17 U.S.C. §105) | <https://github.com/imagej/ImageJ> |
