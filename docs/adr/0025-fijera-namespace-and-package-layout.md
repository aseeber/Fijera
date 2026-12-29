---
status: accepted
date: 2026-12-28
deciders: aseeber
supersedes:
superseded-by:
---

# 25. The `fijera` public namespace, the `src/{fijera,pyfiji,ij}` layout, and the selective alias policy

## Context

The repository began as **PyFiji** (`src/pyfiji/`), a pure-Python reimplementation of
ImageJ 1.x with a Fiji-style desktop GUI. Before the first public package release, two
concrete constraints collided:

1. **PyPI distribution collision.** An unrelated `pyfiji 1.0.0` distribution already exists
   on PyPI. Publishing under `pyfiji` is not possible without a PEP 541 transfer, which is
   inappropriate for an occupied package name and unnecessary for an independent project.
2. **Dual purpose and expanding public surface.** By `v0.7.0`, the project serves two
   connected roles out of one wheel:
   - **Layer A & compatibility:** pure-Python ImageJ 1.54p parity (`ij1/`), a headless
     `.ijm` macro engine and CLI, a Fiji/Jython `from ij import ...` compatibility facade
     (`src/ij/`), and an optional PySide6 desktop GUI (`ui/`).
   - **Layer B & grading core:** a 42-module cleanroom MITNC-1.0 bioimaging and format
     library (`ext/`, `api.py`) plus the versioned benchmark/conformance grading core
     (`bench_core.py`, [ADR 0024](0024-bench-core-and-contracts.md)).

At the same time, the repository carries roughly 60 `--check` verification instruments
(`tools/check_sweep.py`, `tools/check_clauses.py`, `tools/port_barrier.py`,
`tools/claim_audit.py`, `tools/command_survey.py`, `tests/test_provenance.py`, and
companions), hundreds of test modules, and an immutable evidence archive
(`docs/wayfinder/`, `CONTEXT.md`, ADRs 0001–0023) that reference `src/pyfiji/` directly.

Renaming the public brand and PyPI distribution to **Fijera** (`fijera`) without breaking
the existing verification ratchets or downstream callers requires an explicit package
layout and compatibility boundary.

## Decision

### 1. Project brand and distribution name: `fijera`

The public brand, PyPI distribution (`[project] name = "fijera"`), primary CLI entry point
(`fijera`), Conda recipe (`fijera` / `fijera-headless`), documentation site, and default
home directory (`~/Fijera/Fijera_Prefs.txt`, `~/Fijera/crash.log`;
[ADR 0022](0022-what-pyfiji-writes.md) `#684` addendum) are **Fijera**. No PEP 541 transfer
of `pyfiji` is pursued.

### 2. Three-package source layout (`src/{fijera,pyfiji,ij}`)

The `fijera` wheel ships three top-level packages (`packages = ["src/fijera", "src/pyfiji",
"src/ij"]` in `pyproject.toml`), each with its own PEP 561 `py.typed` marker:

| Package | Role | Imports `PySide6` eagerly? |
| --- | --- | --- |
| **`src/fijera/`** | Public user-facing namespace, live `sys.meta_path` alias finder (`_alias.py`), and `fijera` CLI entry point (`__main__.py`). | Never |
| **`src/pyfiji/`** | Canonical implementation tree: Layer A (`ij1/`), Layer B (`ext/`, `api.py`, `bench_core.py`), directory plugin loader (`plugins.py`), optional Qt GUI (`ui/`, `painter.py`, `demo.py`), CLI implementation (`__main__.py`), and internal Fiji-measurement/raster modules. | Never (except `ui/` when imported explicitly) |
| **`src/ij/`** | Fiji/Jython camelCase compatibility facade (`from ij import IJ, ImagePlus`, `ij.process`, `ij.gui`, `ij.io`, `ij.measure`, `ij.plugin`, `ij.text`, ...) backed directly by `pyfiji.ij1` with zero-copy NumPy interop. | Never |

### 3. Selective 8-of-14 proxy policy (`fijera._alias._ALLOWED_ROOTS`)

`src/fijera/_alias.py` installs a `sys.meta_path` finder (`_FijeraAliasFinder`) that
exposes live `_AliasModule` proxies forwarding attribute reads, writes, and deletions to
the canonical `pyfiji.*` module objects so module globals (such as `macro.batch_mode`,
`executer.COMMANDS`, and `WindowManager`) remain identical regardless of import order
(`tests/test_fijera_alias_order.py`).

Of the 14 non-dunder root modules/subpackages under `src/pyfiji/`, **exactly 8** are
proxied through `fijera.*`:

- **Proxied public roots (8):** `api`, `ext`, `ij1`, `ui`, `plugins`, `painter`, `demo`,
  and `bench_core`.
- **Internal roots kept exclusively under `pyfiji.*` (6):** `fiji_bridge` (plus
  `fiji_bridge_rows.tsv`), `fiji_hooks`, `fiji_menubar`, `fiji_status_bar`,
  `fiji_toolset`, and `raster_painter`.

The 6 omitted modules are **Fiji-measurement and internal rasterization machinery**:
measured Fiji 2.14.0 window/toolbar/menubar geometry, JAR-bridge tables, SciJava hook
scanners, and Qt-free raster helpers consumed by `pyfiji.ui`, `pyfiji.ij1`, and `tools/*`
instruments. Keeping them out of `fijera.*` draws a clean line between supported public
namespaces and internal verification/layout plumbing.

### 4. Display-free `fijera.__all__`

`src/fijera/__init__.py` sets:

```python
__all__ = ["__version__", "api", "ext", "ij1"]
```

GUI modules (`ui`, `painter`, `demo`) and specialized roots (`plugins`, `bench_core`) are
deliberately omitted from `fijera.__all__` and resolved lazily via `fijera.__getattr__`
(and listed by `__dir__`). This guarantees that `import fijera`, `from fijera import *`,
and headless library/CLI invocations (`fijera.api`, `fijera.ext`, `fijera.ij1`,
`fijera.bench_core`) never trigger a `PySide6` import on bare headless installs
(`pip install fijera`, enforced by `tests/test_fijera_brand.py` and
`packaging/release_check.py`).

### 5. `src/pyfiji/` remains canonical for `--check` ratchets and provenance

`src/pyfiji/` is **not** physically moved to `src/fijera/` in the `v0.7.x` line:

- `tests/test_provenance.py`, `tools/port_barrier.py`, `tools/claim_audit.py`,
  `tools/command_survey.py`, `tools/check_sweep.py`, `tools/check_clauses.py`, and
  companion instruments walk `src/pyfiji/` as the single canonical source tree.
- Keeping one physical source tree avoids duplicating files, prevents stale-copy drift,
  and preserves the provenance and barrier invariants without a high-churn repository-wide
  move that adds zero runtime capability for users.

### 6. Four-tier legacy-naming boundary

To keep user-visible surfaces unambiguously **Fijera** without breaking existing scripts,
plugins, or historical evidence, legacy `pyfiji` identifiers are partitioned into four
tiers:

1. **Tier 1 — User-facing brand (uses `Fijera` / `fijera`):** desktop window title,
   status-bar version line, and About box version line ([ADR 0005](0005-fiji-window-target.md)
   addendum); generated HTML QC reports and BIDS `Software` sidecar field; CLI `--help`
   output; `<<Fijera: ...>>` `IJ.log` diagnostics; `<fijera-script>` fallback filename;
   `register_python_extensions` aliases (`"Fijera"`, `"fijera"` alongside legacy aliases);
   `"fijera_version"` in provenance JSON (alongside `"pyfiji_version"`); shipped reference
   plugins under `examples/plugins/` (`fijera-*` package names, `fijera.plugins` entry
   points, `Plugins>Fijera Examples` / `Plugins>Fijera Bioimaging`, `from fijera ...`);
   and active user/contributor documentation.
2. **Tier 2 — Compatibility & wire/serialization contracts (retained indefinitely through
   `v0.x`):** `import pyfiji`, the `pyfiji` CLI entry point, the `pyfiji.plugins`
   entry-point group alongside `fijera.plugins`, `<plugin>/pyfiji.config` drop-in files,
   the `register_pyfiji_plugin(menus)` hook name, `PYFIJI_OUTPUT_DIR` /
   `PYFIJI_INPUT_FILE` / `PYFIJI_SCENE` environment variables alongside `FIJERA_*`,
   `"pyfiji_version"` keys alongside `"fijera_version"`, the `"pyfiji.quarep-limi/v1"`
   report schema identifier, the `"pyfiji_calibration"` xarray attribute, one-way read-only
   migration from `~/PyFiji/PyFiji_Prefs.txt`, and Layer-A `NotTranscribed` error prefixes.
3. **Tier 3 — Physical source directory rename (`src/pyfiji/` -> `src/fijera/`):** deferred;
   only worth considering in a planned breaking/major migration alongside updating all
   `tools/*.py` ratchets.
4. **Tier 4 — Historical and evidentiary archives (never rewritten):** `docs/wayfinder/`,
   ADRs 0001–0023 bodies, `docs/map/decisions.md`, the `CONTEXT.md` cautions archive,
   historical release notes (`docs/releases/v0.2.0.md`–`v0.4.0.md`), and historical issue
   URLs (`github.com/aseeber/PyFiji/issues/<N>`).

## Consequences

- **Users install and import `fijera` everywhere.** `pip install fijera`, `fijera ...`,
  `from fijera import api`, `from fijera.bench_core import ...`, and `from ij import IJ`
  are the documented public surfaces, while pre-rename `pyfiji` scripts and plugins keep
  working without modification.
- **One canonical copy of every module.** Live proxy forwarding ensures no dual-state bugs
  between `fijera.*` and `pyfiji.*`, and keeps `port_barrier`, `test_provenance`, and all
  `--check` sweeps anchored to a single tree.
- **Explicit public/internal boundary.** The 8-of-14 allowlist prevents accidental public
  coupling to internal Fiji-measurement modules (`fiji_bridge`, `fiji_hooks`,
  `fiji_menubar`, `fiji_status_bar`, `fiji_toolset`, `raster_painter`).
- **Predictable contributor onboarding.** Contributors see clearly in `CONTRIBUTING.md`
  and `src/pyfiji/__init__.py` why `src/fijera/`, `src/pyfiji/`, and `src/ij/` coexist.

## Considered options

- **Physically move `src/pyfiji/` to `src/fijera/` and leave a `src/pyfiji/` shim.**
  Rejected for `v0.7.x`: breaks or rewrites dozens of `--check` tools, `test_provenance`
  paths, and internal test references while delivering the exact same runtime import
  surface users already get from `fijera._alias`.
- **Proxy all 14 `src/pyfiji/` roots unconditionally under `fijera.*`.** Rejected: exposes
  internal Fiji-measurement tables and `raster_painter` as public API and weakens the
  boundary between user-facing modules and verification fixtures.
- **Include `ui` in `fijera.__all__`.** Rejected: breaks the display-free guarantee for
  headless installs (`pip install fijera`) whenever callers inspect or wildcard-import
  `fijera`.
- **Pursue a PEP 541 transfer for `pyfiji` on PyPI.** Rejected: `pyfiji 1.0.0` is an
  existing unrelated package; owning `fijera` cleanly avoids trademark/namespace disputes
  and lets packaging proceed immediately.
