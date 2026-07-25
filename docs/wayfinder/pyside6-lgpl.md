# PySide6 under LGPLv3: what it permits and what it obliges

Research asset for [Confirm PySide6's LGPL terms allow PyFiji's intended distribution](https://github.com/aseeber/PyFiji/issues/10).

> **Not legal advice.** This records what the licence text says, what the licence steward and The Qt Company say, and what PyFiji's own dependency tree measurably does. One question here — whether handing the app to a colleague is "conveying" — is a legal judgement about a specific corporate structure, and it is flagged as such rather than answered.

| | |
| --- | --- |
| Question | Does LGPLv3 permit how PyFiji will be distributed, and what must ship? |
| Method | LGPLv3 and GPLv3 texts read verbatim; the licence metadata and files inside the installed wheels; the Qt Company's own obligations page; the loaded-module list and on-disk footprint measured on this machine. |
| Versions | PySide6 / PySide6-Essentials / PySide6-Addons / shiboken6 all **6.11.1**. Licence texts from the SPDX license-list-data canonical copies. |

## The short answer

**Yes, with three conditions.** Depend on `pyside6-essentials` rather than the `pyside6` metapackage; never ship a PyInstaller **one-file** bundle; ship the two licence texts plus a notice. All three are cheap, and together they make the one genuinely legal question moot.

## 1. Which licence applies

All four wheels declare the same **disjunction** in their metadata:

```
License: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only
```

PyFiji elects **LGPLv3**, the least restrictive of the three. The wheels' own description confirms there is nothing special to obtain:

> "PySide6 is available under both Open Source (LGPLv3 or GPLv2 or GPLv3) and commercial license. Using PyPi is the recommended installation source, because the content of the wheels is valid for both cases."

**But the wheels ship no open-source licence text.** The only `License-File` in any of the four `dist-info` directories is `LicenseRef-Qt-Commercial.txt`, which is a pointer to commercial terms:

> "Licensees holding valid commercial Qt licenses may use this software in accordance with the the terms contained in a written agreement between you and The Qt Company."

So the LGPLv3 and GPLv3 texts that §4 requires PyFiji to ship must be sourced separately. That is a real, easily-missed obligation gap.

## 2. Is internal distribution "conveying"? — a legal judgement

LGPLv3 §4's obligations attach to *conveying* a Combined Work. LGPLv3 §0 binds the term to GPLv3, and GPLv3 §0 defines it:

> "To 'propagate' a work means to do anything with it that, without permission, would make you directly or secondarily liable for infringement under applicable copyright law, except executing it on a computer or modifying a private copy. Propagation includes copying, distribution (with or without modification), making available to the public, and in some countries other activities as well."

> "To 'convey' a work means any kind of propagation that enables other parties to make or receive copies."

Note what this does: it **defers to applicable copyright law**. Whether handing a bundle to a colleague makes you "directly or secondarily liable for infringement" is a question about the entity, the employment relationship and the jurisdiction — not something the licence answers.

The licence steward's own position, from the [GNU licence FAQ](https://www.gnu.org/licenses/gpl-faq.html), is that intra-organisation copies are not distribution:

> "Is making and using multiple copies within one organization or company 'distribution'?" — "No, in that case the organization is just making the copies for itself."

with an important limit: transferring copies to other organisations or individuals *is* distribution, and **providing copies to contractors for use off-site is distribution**.

*(This FAQ text is quoted from search results; gnu.org returned HTTP 429 on every direct fetch attempt from this machine. The canonical URL is above and should be checked before anyone relies on it.)*

**Practical conclusion: do not rely on this.** Sections 3 and 4 below cost almost nothing to satisfy, and satisfying them means the question never has to be answered. Escalate to whoever owns legal/IP at the company only if PyFiji is ever going to reach:

- a contractor working off-site,
- a collaborator at another institution,
- another legal entity in the group, or
- the public.

## 3. The relinking obligation — already satisfied, and demonstrated

LGPLv3 §4(d) gives two alternatives, verbatim:

> **d) Do one of the following:**
>
> **0)** Convey the Minimal Corresponding Source under the terms of this License, and the Corresponding Application Code in a form suitable for, and under terms that permit, the user to recombine or relink the Application with a modified version of the Linked Version to produce a modified Combined Work, in the manner specified by section 6 of the GNU GPL for conveying Corresponding Source.
>
> **1)** Use a suitable shared library mechanism for linking with the Library. A suitable mechanism is one that **(a) uses at run time a copy of the Library already present on the user's computer system, and (b) will operate properly with a modified version of the Library that is interface-compatible with the Linked Version.**

d)(1) is the easy path, and PyFiji takes it. Both of its conditions were tested rather than assumed.

**(a) — separate shared libraries, loaded at run time.** Probing the process before and after `import PySide6.QtWidgets`:

| Library | Loaded from | Size |
|---|---|---|
| `Qt6Core.dll` | `.venv/lib/site-packages/PySide6/` | 9.99 MB |
| `Qt6Gui.dll` | same | 9.15 MB |
| `Qt6Widgets.dll` | same | 6.29 MB |
| `shiboken6.abi3.dll` | `.venv/lib/site-packages/shiboken6/` | 0.37 MB |

None is loaded before the import; each resolves by name from its own file on disk. That is a shared library mechanism in the ordinary sense.

**(b) — the mechanism honours a replaced library.** Directly demonstrated:

1. `Qt6Core.dll` recorded at sha256 `65fe6224b6c47a15…`, 10,480,440 bytes.
2. Replaced with a byte-different but interface-identical copy — benign overlay data appended, which the PE loader ignores — sha256 `0253b08c76acf0b0…`, 10,480,479 bytes.
3. `python -m pyfiji` ran normally: main window 609×72, menu bar 21 px, all metrics unchanged.
4. Confirmed the process had loaded *the replaced file*, by hashing the path returned by `GetModuleFileNameW` and finding the trailing marker present.
5. Restored from backup and verified byte-identical to the original; test suite green.

So a user who swaps in their own interface-compatible Qt build gets an application that runs against it. §4(d)(1) is met.

### The constraint this puts on packaging

**A PyInstaller one-file bundle would break it.** Qt frozen inside a self-extracting executable is not "already present on the user's computer system" in any useful sense, and the user cannot replace it without rebuilding the bundle — so d)(1) fails and the only remaining route is d)(0), conveying relinkable Application Code. That is a much heavier obligation for no benefit.

**One-dir, a plain venv, or a conventional installer all keep d)(1) satisfied**, because the Qt DLLs stay as separate replaceable files.

The Qt Company draws the same line, in its own words:

> "In case of dynamic linking, it is possible, but not mandatory, to keep application source code proprietary as long as it is 'work that uses the library.'"

> "In case of static linking of the library, the application itself may no longer be 'work that uses the library' and thus become subject to LGPL."

## 4. Notices and the source offer — what must actually ship

§4(a)–(c) and §4(e), verbatim:

> **a)** Give prominent notice with each copy of the Combined Work that the Library is used in it and that the Library and its use are covered by this License.
>
> **b)** Accompany the Combined Work with a copy of the GNU GPL and this license document.
>
> **c)** For a Combined Work that displays copyright notices during execution, include the copyright notice for the Library among these notices, as well as a reference directing the user to the copies of the GNU GPL and this license document.
>
> **e)** Provide Installation Information, but only if you would otherwise be required to provide such information under section 6 of the GNU GPL, and only to the extent that such information is necessary to install and execute a modified version of the Combined Work…

Concretely:

| Obligation | What it means here |
|---|---|
| §4(a) | A prominent notice that PyFiji uses Qt via PySide6 and that Qt is under LGPLv3. |
| §4(b) | **Two** texts: the LGPLv3 *and* the GPLv3. LGPLv3 is written as a set of additional permissions on top of GPLv3, so both are required. Neither ships in the wheels. |
| §4(c) | **This one will bite.** ij1 has an About box, so PyFiji will have one. Whatever displays copyright notices at run time must include Qt's, plus a pointer to the licence copies. |
| §4(d) | Satisfied by d)(1), see above — no source offer for Qt is required. |
| §4(e) | Not triggered: §6 GPL's Installation Information applies to User Products/consumer devices, not a desktop app installed by its own users. Worth revisiting only if PyFiji is ever shipped on locked-down hardware. |

Note what is **not** required: PyFiji's own source code. Under dynamic linking PyFiji is an "Application" using the Library's interface, so §4's preamble — conveying "under terms of your choice" — leaves PyFiji's licensing free.

The Qt Company's summary of the same duties:

> "The user of an application or device created with LGPL library has to be notified of their rights by providing a copy of the LGPL license text to the user and displaying a prominent notice about using the LGPL library."

## 5. `pyside6-addons` is not needed, and it is most of the weight

PyFiji imports exactly three Qt modules — `QtCore`, `QtGui`, `QtWidgets` — and all three are in `pyside6-essentials`. `pyside6-addons` supplies Qt3D, Charts, Multimedia, PDF, Quick3D and **WebEngine**, none of which PyFiji touches.

Measured from each distribution's own `RECORD`, on this machine:

| Distribution | Files | Size |
|---|---|---|
| `pyside6` (metapackage: stubs + `.pyi`) | 71 | 4.8 MB |
| `pyside6-essentials` | 2,492 | **203.2 MB** |
| `pyside6-addons` | 1,315 | **436.7 MB** |
| `shiboken6` | 72 | 2.9 MB |
| **total** | | **647.6 MB** |

The single largest file in the tree is `Qt6WebEngineCore.dll` at **195.3 MB** — a complete Chromium — followed by 83 MB of WebEngine devtools resource packs.

**Dropping addons removes 436.7 MB, about 67% of the installed tree**, and with it every licence question attaching to Chromium and the bundled FFmpeg (`avcodec-61.dll`, 13.3 MB). `pyside6` depends on both essentials *and* addons, so the fix is to depend on `pyside6-essentials` directly.

**This corrects ADR 0002**, which recorded "~120 MB in the dependency tree". That figure is roughly the compressed wheel download, not the installed footprint. Installed: 647.6 MB as the bake-off had it, ~206 MB with essentials only.

Further reduction is available inside essentials but is packaging work rather than licensing: `opengl32sw.dll` (19.7 MB software OpenGL fallback) and `resources/icudtl.dat` (10.0 MB ICU data) are both candidates.

## 6. The fallback was not needed

The ticket provided for a "no" reopening ADR 0002 in favour of wxPython. The answer is yes, so ADR 0002 stands on its merits. Nothing here is a reason to revisit the toolkit.

## What could not be established

- **gnu.org was unreachable** — HTTP 429 on every attempt, across three URLs. The LGPLv3 and GPLv3 texts were therefore read from SPDX's canonical copies (`spdx/license-list-data`), which match the FSF texts, and the FAQ answer in §2 is quoted at second hand. Anyone relying on §2 should read the FAQ directly.
- **Whether the company treats colleagues as "other parties"** is the legal judgement flagged in §2 and is not answerable from documents.
- **The Qt binary-compatibility policy page** returned 404 at the expected URL, so §3(b) rests on the demonstration above rather than on Qt's published ABI guarantee.
