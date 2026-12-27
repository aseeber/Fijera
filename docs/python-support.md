# Python & Core Dependency Support Policy (SPEC 0)

Fijera (formerly PyFiji) follows [Scientific Python **SPEC 0** — Minimum Supported Dependencies](https://scientific-python.org/specs/spec-0000/) for choosing when minimum supported versions of Python and core scientific packages advance.

## Support windows

Under SPEC 0:

- **Python**: support is maintained for at least **3 years** (36 months) after a Python minor release's initial release date.
- **Core scientific packages** (such as NumPy): support is maintained for at least **2 years** (24 months) after a core package minor release's initial release date.

Minimum supported versions are only raised in minor or major Fijera releases, never in patch releases, and are always declared in [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml).

## Current baseline (`pyproject.toml`)

The current declared floors in [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml) are:

| Package | Declared floor | Notes |
| --- | --- | --- |
| Python | `>=3.10` | Tested in CI on Python 3.10 and 3.12 across Windows, macOS, and Linux |
| `numpy` | `>=1.24` | Core array storage and zero-copy `fijera.api` / `pyfiji.api` bridge |
| `tifffile` | `>=2023.7.10` | TIFF / OME-TIFF I/O |
| `Pillow` | `>=10` | JPEG, GIF, and PNG decoding |
| `simplejpeg` | `>=1.9` | 4:4:0 JPEG chroma upsampling parity |
| `PySide6-Essentials` *(optional `[gui]` extra)* | `>=6.5` | Optional desktop GUI layer (`fijera.ui` / `pyfiji.ui`; not required for headless `pip install fijera`; `!=6.12.0` on Linux Python `<3.11`) |

Optional dependency extras (`[gui]`, `[codecs]`, `[formats]`, `[packaging]`, `[all]`, `[dev]`) follow the same lower-bound floor convention in [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml).

## Lower-bound floors without upper caps

Per [ADR 0015](https://github.com/aseeber/Fijera/blob/main/docs/adr/0015-evidence-for-another-implementation.md) and [`pyproject.toml`](https://github.com/aseeber/Fijera/blob/main/pyproject.toml), dependencies declare lower-bound `>=` floors without `<` upper-bound ceilings so security and bugfix updates are not blocked. Regressions introduced by newer dependency releases are caught by the digest, workflow, and pre-release gates rather than preemptive version caps.

## Verification

- **CI matrix**: [`.github/workflows/ci.yml`](https://github.com/aseeber/Fijera/blob/main/.github/workflows/ci.yml) tests Fijera on `ubuntu-latest`, `macos-latest`, and `windows-latest` with Python `3.10` and `3.12`.
- **Pre-release gate**: [`packaging/release_check.py`](https://github.com/aseeber/Fijera/blob/main/packaging/release_check.py) validates version consistency, governance and license files, one-folder prerequisites, display-free imports, and headless CLI smoke checks (with `tomli` fallback on Python 3.10).
- **Hygiene gate**: `tests/test_repo_hygiene.py` checks that `docs/python-support.md` stays aligned with `pyproject.toml`'s `requires-python` and `numpy` floor.

For details on what has been verified against ImageJ 1.54p and Fiji 2.14.0, see [`docs/validation.md`](validation.md). For where to ask questions or report issues, see [`SUPPORT.md`](https://github.com/aseeber/Fijera/blob/main/SUPPORT.md).
