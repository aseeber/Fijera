# Packaging PyFiji

PyFiji is licensed under the MIT License (`LICENSE`) and ships Qt via `PySide6-Essentials`
under LGPLv3 (`licenses/NOTICE.md`, `licenses/LGPL-3.0.txt`, `licenses/GPL-3.0.txt`).
Per [ADR 0004](../docs/adr/0004-lgpl-compliance.md), standalone binaries are always built
as a **one-folder** (`COLLECT`) distribution so the Qt shared libraries stay replaceable on
disk, never as a one-file bundle.

## Python Wheel

The wheel backend is `hatchling` (configured in `pyproject.toml`). It packages both
`pyfiji` and the Fiji-compatible `ij` shim alongside `pyfiji/licenses/*` and `LICENSE`.

Using `pip`:

```bash
pip wheel --no-deps .
```

Using `hatch`:

```bash
hatch build
```

## Windows One-Folder Bundle (PyInstaller)

1. Install the optional packaging dependency:

   ```bash
   pip install -e ".[packaging]"
   ```

2. Validate the spec and required packaging paths (works without PyInstaller installed):

   ```bash
   python packaging/build_onefolder.py --check
   ```

3. Build the one-folder bundle:

   ```bash
   python packaging/build_onefolder.py
   ```

This invokes `PyInstaller --noconfirm --clean packaging/pyfiji.spec` and produces
`dist/pyfiji/pyfiji.exe` with `console=True` (so `--batch` output writes cleanly to stdout),
dynamically linked Qt libraries, and the required licence notices under `pyfiji/licenses/`.

Example headless invocation from the built folder:

```powershell
dist\pyfiji\pyfiji.exe --no-prefs --batch path\to\script.ijm
```
