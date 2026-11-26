# Third-party notices

This file is the prominent notice required by **LGPLv3 section 4(a)**. See
[ADR 0004](../docs/adr/0004-lgpl-compliance.md) for why each item is here and
[`docs/wayfinder/pyside6-lgpl.md`](../docs/wayfinder/pyside6-lgpl.md) for the
evidence behind it. It must ship with every copy of PyFiji.

## Qt, via PySide6

**PyFiji uses the Qt toolkit through the PySide6 Python bindings. Qt, PySide6 and
Shiboken are used under the GNU Lesser General Public License, version 3
(LGPLv3), and their use is covered by that licence.**

- Copyright © The Qt Company Ltd and other contributors.
- Components used: `PySide6-Essentials` and `shiboken6` — specifically the
  `QtCore`, `QtGui` and `QtWidgets` modules and the Qt libraries they load
  (`Qt6Core`, `Qt6Gui`, `Qt6Widgets`, plus the `qwindows` platform plugin).
  PyFiji does **not** use `PySide6-Addons`.
- Upstream: <https://www.qt.io/> and <https://pyside.org/>
- Source: <https://code.qt.io/cgit/pyside/pyside-setup.git/>

The full licence texts accompany this notice, as LGPLv3 section 4(b) requires
both of them:

- [`LGPL-3.0.txt`](LGPL-3.0.txt) — the GNU Lesser General Public License v3
- [`GPL-3.0.txt`](GPL-3.0.txt) — the GNU General Public License v3, which LGPLv3
  is written as a set of additional permissions on top of

### Your right to replace the Qt libraries

PyFiji links Qt **dynamically**. The Qt libraries are distributed as separate
shared library files (`Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll` and the
matching binding modules), loaded by name at run time from the PyFiji
installation.

You may replace any of them with your own build of the corresponding library,
provided it is interface-compatible with the version PyFiji was built against,
and PyFiji will run against your version. Nothing in PyFiji's packaging prevents
this: replace the file in place and restart the application.

This is how PyFiji satisfies LGPLv3 section 4(d)(1). **PyFiji is therefore never
distributed as a single-file bundle with Qt frozen inside**, because that would
remove your ability to do this.

## Liberation Sans

**PyFiji may bundle the Liberation Sans font, used under the SIL Open Font
License, version 1.1.**

- Copyright © Red Hat, Inc., with Liberation being a trademark of Red Hat.
- Why: PyFiji's UI text is set in Arial, which cannot be redistributed.
  Liberation Sans is metric-compatible with Arial, so it substitutes without
  changing any layout dimension. See [ADR 0003](../docs/adr/0003-font-faces.md).
- Upstream: <https://github.com/liberationfonts/liberation-fonts>

The full SIL Open Font License v1.1 text accompanies this notice:

- [OFL-1.1.txt](OFL-1.1.txt) — the SIL Open Font License, Version 1.1 (26 February 2007)

## ImageJ 1.x

PyFiji reproduces ImageJ 1.x's appearance and behaviour, transcribed from its
source. **ImageJ 1.x is in the public domain** — developed at the US National
Institutes of Health by a federal employee, and so not subject to copyright under
17 U.S.C. §105. No licence obligation attaches, and this entry is recorded for
attribution only.

- Upstream: <https://github.com/imagej/ImageJ>

## Libraries frozen into the standalone app

The standalone one-folder builds attached to each GitHub release also contain
these Python libraries, together with the native code their wheels vendor. Each
library's own licence files ship inside the bundle, in its `*.dist-info` folder,
and `packaging/build_onefolder.py` refuses to finish a bundle without them.

| Library | Licence |
| --- | --- |
| [NumPy](https://numpy.org/) | BSD-3-Clause, with 0BSD, MIT, Zlib and CC0-1.0 for code it vendors |
| [Pillow](https://python-pillow.github.io/) | MIT-CMU, with the licences of the image libraries its wheels bundle |
| [tifffile](https://github.com/cgohlke/tifffile) | BSD-3-Clause |
| [simplejpeg](https://gitlab.com/jfolz/simplejpeg) | MIT |
| [imagecodecs](https://github.com/cgohlke/imagecodecs), when built with the `codecs` extra | BSD-3-Clause |

Installing PyFiji with `pip` installs these libraries separately instead, each
carrying its own licence.
