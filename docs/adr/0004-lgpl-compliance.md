---
status: accepted
date: 2026-07-25
deciders: aseeber
supersedes:
superseded-by:
---

# 4. PyFiji ships Qt under LGPLv3: essentials only, never one-file, notices included

## Context

[ADR 0002](0002-gui-toolkit.md) chose PySide6, putting **LGPLv3** in the dependency tree for the first time — every rejected candidate was permissive (Tkinter stdlib, wxPython's wxWindows licence, Dear PyGui MIT). That made it a cost the toolkit decision introduced rather than an inherited constraint, and an unacceptable answer would have reopened ADR 0002.

It does not. The answer is yes, and the obligations are cheap. Full evidence: [`docs/wayfinder/pyside6-lgpl.md`](../wayfinder/pyside6-lgpl.md).

**This is not legal advice.** One question below — whether handing the app to a colleague is "conveying" — is a legal judgement, and it is treated as one.

## Decision

**Elect LGPLv3. Depend on `pyside6-essentials`. Never ship a one-file bundle. Ship the notices.**

### 1. LGPLv3, elected from the disjunction

All four wheels declare `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. PyFiji elects **LGPLv3**, the least restrictive. Nothing needs to be obtained: the wheels' own metadata says their content "is valid for both cases", open source and commercial.

### 2. Runtime dependency is `pyside6-essentials`, not `pyside6`

PyFiji imports exactly `QtCore`, `QtGui` and `QtWidgets`, all in essentials. Proven rather than reasoned: with the main window shown, **zero** of the 99 modules loaded in the process come from `pyside6-addons`. The 11 that come from essentials are Qt6Core/Gui/Widgets, the three `.pyd` bindings, the `qwindows` platform plugin, `qmodernwindowsstyle`, `pyside6.abi3.dll` and two MSVC runtime DLLs — about 38 MB of actually-loaded library.

Measured installed footprint:

| Distribution | Size |
|---|---|
| `pyside6-essentials` | 203.2 MB |
| `pyside6-addons` | **436.7 MB** |
| `pyside6` (metapackage, stubs) | 4.8 MB |
| `shiboken6` | 2.9 MB |
| total | **647.6 MB** |

`Qt6WebEngineCore.dll` alone is **195.3 MB** — a whole Chromium — plus 83 MB of WebEngine devtools resources and a bundled FFmpeg. Dropping addons removes **67% of the tree** and every licence question attaching to Chromium and FFmpeg.

`pyside6` requires both essentials and addons, so the metapackage cannot be used to get one without the other.

### 3. The relinking obligation is met by §4(d)(1), and never by a one-file bundle

§4(d)(1) accepts a "suitable shared library mechanism", defined as one that "(a) uses at run time a copy of the Library already present on the user's computer system, and (b) will operate properly with a modified version of the Library that is interface-compatible with the Linked Version."

Both conditions were **tested**:

- (a) Importing PySide6 loads `Qt6Core.dll`, `Qt6Gui.dll`, `Qt6Widgets.dll` and `shiboken6.abi3.dll` by name, each from its own file on disk, none loaded beforehand.
- (b) `Qt6Core.dll` was replaced with a byte-different, interface-identical copy; PyFiji ran normally and was confirmed to have loaded the replaced file by hash. Restored afterwards.

**So PyFiji must be distributed with the Qt libraries as separate replaceable files** — a plain venv, a PyInstaller **one-dir** bundle, or a conventional installer. A PyInstaller **one-file** bundle is ruled out: Qt frozen inside a self-extracting executable is not replaceable, d)(1) fails, and the only fallback is d)(0) — conveying relinkable Application Code — which is far heavier for no benefit.

This is a hard constraint on the still-open packaging work, not a preference.

### 4. What ships

Per §4(a)–(c), and none of it is provided by the wheels — their only licence file is a pointer to *commercial* terms:

- [`licenses/LGPL-3.0.txt`](../../licenses/LGPL-3.0.txt) and [`licenses/GPL-3.0.txt`](../../licenses/GPL-3.0.txt). **Both** are required: LGPLv3 is drafted as additional permissions on top of GPLv3.
- [`licenses/NOTICE.md`](../../licenses/NOTICE.md) — the §4(a) prominent notice, naming Qt and PySide6/Shiboken, their licence, and where the texts are.
- **When PyFiji gains an About box** — `Help > About ImageJ...`, and it will, because ij1 has one — §4(c) requires Qt's copyright notice among the notices it displays, plus a pointer to the licence copies. Tracked as a consequence below rather than deferred silently.

§4(e) Installation Information is not triggered: §6 GPL's provision covers User Products and consumer devices, not a desktop application its own users install.

PyFiji's own source is **not** implicated. Under dynamic linking PyFiji is an "Application" using the Library's interface, and §4's preamble permits conveying the Combined Work "under terms of your choice".

### 5. Internal distribution: comply anyway rather than rely on the exemption

LGPLv3's obligations attach to *conveying*, which GPLv3 §0 defines by reference to what "would make you directly or secondarily liable for infringement under applicable copyright law". The licence defers to copyright law, so whether giving a colleague a copy counts is a legal judgement about the entity and jurisdiction — not a documented fact.

The FSF's own position is that intra-organisation copies are the organisation copying for itself, with the explicit limit that transfers to other organisations or individuals, and **copies given to contractors for off-site use**, are distribution.

**PyFiji complies as if conveying regardless.** Everything above costs a dependency change, two text files and a notice, so buying certainty is cheaper than establishing the exemption. Escalate to whoever owns legal/IP only before PyFiji reaches a contractor, another institution, another legal entity, or the public.

## Consequences

- **The dependency changes.** `pyproject.toml` requires `PySide6-Essentials`, not `PySide6`. Anyone with the metapackage installed keeps working; new environments get a third of the tree.
- **Type stubs are lost.** The 60 `.pyi` files and `py.typed` live *only* in the `pyside6` metapackage, which cannot be installed without addons. Costs nothing today — no type checker is configured — but a future one means either accepting no Qt stubs or 436 MB on developer machines. A deliberate trade, not an oversight.
- **One-file packaging is off the table**, which removes an option the packaging work might otherwise have reached for. One-dir is the constraint.
- **The About box now has a licence requirement attached** before it can ship. The row is `Help > About ImageJ...` (`ij.plugin.AboutBox`); whoever builds it owes Qt's copyright notice and a pointer to `licenses/` inside the dialog, and nothing in the backlog or the generated ticket body says so — this line is the link.
- **Two licences must be satisfied in one artifact**: Qt's LGPLv3 and, from [ADR 0003](0003-font-faces.md), Liberation Sans' SIL OFL 1.1. Both are notice-and-text obligations, so they compose without conflict.
- **ADR 0002's "~120 MB" is corrected** to 647.6 MB installed, or ~206 MB with essentials only. The old figure was roughly the compressed wheel download.
- **A static Qt build would change the analysis entirely** — Qt's own guidance is that static linking may make the application itself subject to the LGPL. Not a route to take casually.
- **Evidence rests on SPDX's licence texts, not gnu.org**, which returned HTTP 429 on every attempt from this machine. SPDX's copies are canonical, and the one FSF FAQ quotation is second-hand and flagged as such.

## Considered options

**Revert to wxPython.** The fallback ADR 0002 provided for. Not needed — and it would cost an unsettable menu font, a ~5× slower canvas and two drawing APIs to avoid an obligation that amounts to shipping two text files.

**Buy a commercial Qt licence.** Removes the obligations outright. Rejected as disproportionate: the LGPLv3 duties here are satisfied by the layout a normal Python install already produces.

**Rely on the internal-use exemption and ship nothing.** Plausible on the FSF's reading, but it converts a two-file chore into a standing legal question that has to be re-answered every time the audience widens. Rejected for being more expensive than compliance.

**Vendor only the Qt DLLs actually loaded (~38 MB).** Attractive for bundle size, and permitted — the obligation is about replaceability, not completeness. Deferred to the packaging work rather than decided here, because it needs testing against the plugin loading Qt does lazily.
