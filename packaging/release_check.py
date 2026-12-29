"""Pre-release verification gate for Fijera (formerly PyFiji).

    python packaging/release_check.py
    python packaging/release_check.py --wheel dist/fijera-0.7.0-py3-none-any.whl
    python packaging/release_check.py --dist dist

Verifies version consistency, required license and governance files, one-folder
packaging prerequisites, display-free public imports, headless CLI smoke checks,
and (when supplied) a built wheel and/or one-folder distribution bundle.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
from typing import Any

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"
CITATION_PATH = REPO_ROOT / "CITATION.cff"
CONDA_META_PATH = REPO_ROOT / "packaging" / "conda-recipe" / "meta.yaml"
NEXTFLOW_CONFIG_PATH = REPO_ROOT / "examples" / "hpc" / "nextflow.config"
CHANGELOG_PATH = REPO_ROOT / "CHANGELOG.md"
BUILD_ONEFOLDER_PATH = REPO_ROOT / "packaging" / "build_onefolder.py"
RELEASE_WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "release.yml"

REQUIRED_RELEASE_WORKFLOW_TOKENS = (
    "windows-latest",
    "ubuntu-latest",
    "macos-latest",
    "verify_wheel",
    "build_onefolder.py",
    "SHA256SUMS",
)

REQUIRED_GOVERNANCE_AND_LICENSE_FILES = (
    "LICENSE",
    "CITATION.cff",
    "licenses/NOTICE.md",
    "licenses/LGPL-3.0.txt",
    "licenses/GPL-3.0.txt",
    "licenses/OFL-1.1.txt",
    "CONTRIBUTING.md",
)

CORE_DISPLAY_FREE_MODULES = (
    "fijera",
    "fijera.api",
    "fijera.ext",
    "fijera.ij1",
    "pyfiji",
    "pyfiji.api",
    "pyfiji.bench_core",
    "pyfiji.ext",
)


def discover_display_free_modules(src_dir: pathlib.Path = SRC_DIR) -> tuple[str, ...]:
    """Discover all public display-free modules under ``src_dir``.

    Covers the core public entry points, ``pyfiji.bench_core``, every
    ``pyfiji.ext.*`` submodule on disk (sorted for determinism, excluding
    ``__init__.py`` and private underscore files), and ``ij``.
    """
    ext_dir = pathlib.Path(src_dir) / "pyfiji" / "ext"
    ext_modules = tuple(
        f"pyfiji.ext.{path.stem}"
        for path in sorted(ext_dir.glob("*.py"))
        if path.stem != "__init__" and not path.stem.startswith("_")
    )
    return (*CORE_DISPLAY_FREE_MODULES, *ext_modules, "ij")


PUBLIC_DISPLAY_FREE_MODULES: tuple[str, ...] = discover_display_free_modules()

#: Extra modules an *installed* artifact must import cleanly (run via `check_display_free_imports`
#: given ``cwd=<temp dir>``). Kept apart from `PUBLIC_DISPLAY_FREE_MODULES`, which dynamically
#: discovers every Layer-B ``pyfiji.ext.*`` module alongside the core display-free surface.
INSTALLED_ARTIFACT_PROBE_MODULES = (
    "fijera",
    "fijera.api",
    "pyfiji",
    "pyfiji.api",
    "ij",
)


def _ensure_src_on_path() -> None:
    src_str = str(SRC_DIR)
    if src_str not in sys.path:
        sys.path.insert(0, src_str)


def _subprocess_env(*, clear_pythonpath: bool = False) -> dict[str, str]:
    """Environment for probe subprocesses.

    By default ``src/`` is put on ``PYTHONPATH`` (checkout checks). ``clear_pythonpath=True``
    removes ``PYTHONPATH`` instead, so an installed wheel or bundle is probed without
    source-tree leakage.
    """
    env = os.environ.copy()
    if clear_pythonpath:
        env.pop("PYTHONPATH", None)
        return env
    src_str = str(SRC_DIR)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def run_isolated_probe(
    code: str,
    *,
    cwd: pathlib.Path,
    python: str | None = None,
    timeout: int = 60,
) -> subprocess.CompletedProcess[str]:
    """Run ``code`` with ``PYTHONPATH`` cleared from ``cwd`` (a non-checkout temp dir).

    For verifying an installed wheel / artifact: neither ``src/`` nor the checkout root is
    importable by accident.
    """
    return subprocess.run(
        [python or sys.executable, "-c", code],
        cwd=str(cwd),
        env=_subprocess_env(clear_pythonpath=True),
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def _load_build_onefolder() -> Any:
    spec = importlib.util.spec_from_file_location(
        "_pyfiji_build_onefolder", BUILD_ONEFOLDER_PATH
    )
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {BUILD_ONEFOLDER_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_version_consistency() -> tuple[list[str], str]:
    """Verify pyproject.toml name/version matches fijera.__version__ and pyfiji.__version__."""
    _ensure_src_on_path()
    errors: list[str] = []
    if not PYPROJECT_PATH.is_file():
        return [f"missing {PYPROJECT_PATH.relative_to(REPO_ROOT).as_posix()}"], ""

    data = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))
    project = data.get("project", {})
    pyproject_name = project.get("name")
    pyproject_version = project.get("version")

    import fijera
    import pyfiji

    fijera_version = getattr(fijera, "__version__", None)
    pkg_version = getattr(pyfiji, "__version__", None)
    if pyproject_name != "fijera":
        errors.append(
            f"unexpected project.name: pyproject.toml={pyproject_name!r}, expected 'fijera'"
        )
    if not pyproject_version or not pkg_version or not fijera_version:
        errors.append(
            f"missing version string: pyproject.toml={pyproject_version!r}, "
            f"fijera.__version__={fijera_version!r}, pyfiji.__version__={pkg_version!r}"
        )
    elif pyproject_version != pkg_version or fijera_version != pkg_version:
        errors.append(
            f"version mismatch: pyproject.toml={pyproject_version!r}, "
            f"fijera.__version__={fijera_version!r}, pyfiji.__version__={pkg_version!r}"
        )

    expected_ver = str(pyproject_version or pkg_version or "")
    if CITATION_PATH.is_file():
        cff_text = CITATION_PATH.read_text(encoding="utf-8")
        cff_match = re.search(r'(?m)^version:\s*["\']?([^"\'\r\n#]+?)["\']?\s*$', cff_text)
        cff_version = cff_match.group(1).strip() if cff_match else None
        if not cff_version:
            errors.append("CITATION.cff missing version field")
        elif expected_ver and cff_version != expected_ver:
            errors.append(
                f"version mismatch: CITATION.cff={cff_version!r}, pyproject.toml={expected_ver!r}"
            )
    else:
        errors.append("missing CITATION.cff")

    if CONDA_META_PATH.is_file():
        meta_text = CONDA_META_PATH.read_text(encoding="utf-8")
        meta_match = re.search(
            r'(?m)^\{%\s*set\s+version\s*=\s*["\']([^"\']+)["\']\s*%\}\s*$', meta_text
        )
        conda_version = meta_match.group(1).strip() if meta_match else None
        if not conda_version:
            errors.append("packaging/conda-recipe/meta.yaml missing `set version` macro")
        elif expected_ver and conda_version != expected_ver:
            errors.append(
                f"version mismatch: conda-recipe/meta.yaml={conda_version!r}, "
                f"pyproject.toml={expected_ver!r}"
            )

    if NEXTFLOW_CONFIG_PATH.is_file():
        nf_text = NEXTFLOW_CONFIG_PATH.read_text(encoding="utf-8")
        manifest_match = re.search(r"(?s)\bmanifest\s*\{([^}]*)\}", nf_text)
        manifest_body = manifest_match.group(1) if manifest_match else nf_text
        nf_match = re.search(
            r'(?m)^\s*version\s*=\s*["\']([^"\']+)["\']\s*$', manifest_body
        )
        nf_version = nf_match.group(1).strip() if nf_match else None
        if not nf_version:
            errors.append("examples/hpc/nextflow.config missing manifest version field")
        elif expected_ver and nf_version != expected_ver:
            errors.append(
                f"version mismatch: examples/hpc/nextflow.config={nf_version!r}, "
                f"pyproject.toml={expected_ver!r}"
            )
    else:
        errors.append("missing examples/hpc/nextflow.config")

    if CHANGELOG_PATH.is_file():
        cl_text = CHANGELOG_PATH.read_text(encoding="utf-8")
        if expected_ver and not re.search(
            rf"(?m)^##\s+\[{re.escape(expected_ver)}\](?:\s|$)", cl_text
        ):
            errors.append(
                f"CHANGELOG.md missing release heading `## [{expected_ver}]`"
            )
    else:
        errors.append("missing CHANGELOG.md")

    return errors, str(pkg_version or "")


def check_governance_and_licenses() -> list[str]:
    """Verify required top-level governance and license notice files exist."""
    errors: list[str] = []
    for rel in REQUIRED_GOVERNANCE_AND_LICENSE_FILES:
        path = REPO_ROOT / rel
        if not path.is_file():
            errors.append(f"missing required file: {rel}")
        elif path.stat().st_size == 0:
            errors.append(f"required file is empty: {rel}")
    return errors


def check_onefolder_prereqs(build_onefolder: Any) -> list[str]:
    """Verify packaging/build_onefolder.py prerequisites without requiring PyInstaller."""
    return list(build_onefolder.check_prerequisites(require_pyinstaller=False))


def check_release_workflow(workflow_path: pathlib.Path | None = None) -> list[str]:
    """Verify `.github/workflows/release.yml` exists, uses LF endings, and covers 3-OS release steps."""
    path = RELEASE_WORKFLOW_PATH if workflow_path is None else pathlib.Path(workflow_path)
    try:
        rel = path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        rel = str(path)

    if not path.is_file():
        return [f"missing release workflow: {rel}"]

    raw = path.read_bytes()
    if not raw:
        return [f"release workflow is empty: {rel}"]

    errors: list[str] = []
    if b"\r\n" in raw:
        errors.append(f"{rel} must use LF line endings")

    text = raw.decode("utf-8", errors="replace")
    if "\t" in text:
        errors.append(f"{rel} contains tab indentation")

    for token in REQUIRED_RELEASE_WORKFLOW_TOKENS:
        if token not in text:
            errors.append(f"{rel} missing required release pipeline token: {token}")

    return errors


def check_display_free_imports(
    modules: tuple[str, ...] = PUBLIC_DISPLAY_FREE_MODULES,
    *,
    cwd: pathlib.Path | None = None,
) -> list[str]:
    """Verify public modules import cleanly in a fresh subprocess without PySide6.

    The default probes ``modules`` against ``src/`` from the checkout. With ``cwd`` given
    (a non-checkout temp dir) it probes an installed artifact: ``PYTHONPATH`` is cleared and
    nothing from ``src/`` is injected.
    """
    probe = (
        "import importlib, sys\n"
        f"mods = {tuple(modules)!r}\n"
        "for m in mods:\n"
        "    importlib.import_module(m)\n"
        "qt = sorted(m for m in sys.modules if m.startswith('PySide6'))\n"
        "if qt:\n"
        "    print('unexpected PySide6 imports: ' + ', '.join(qt), file=sys.stderr)\n"
        "    raise SystemExit(2)\n"
    )
    if cwd is not None:
        proc = run_isolated_probe(probe, cwd=cwd, timeout=30)
    else:
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            env=_subprocess_env(),
            capture_output=True,
            text=True,
            timeout=30,
        )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip() or f"exit code {proc.returncode}"
        return [f"display-free import probe failed: {detail}"]
    return []


def _is_nonempty_str(value: object) -> bool:
    return isinstance(value, str) and bool(value)


def _is_size(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def validate_info_payload(payload: object, expected_version: str) -> list[str]:
    """Validate the ``--info --json`` payload; return a list of problems (empty when valid)."""
    if not isinstance(payload, dict):
        return [f"--info --json payload is not an object: {type(payload).__name__}"]
    errors: list[str] = []
    for key in ("fijera_version", "pyfiji_version"):
        if payload.get(key) != expected_version:
            errors.append(
                f"--info {key} is {payload.get(key)!r}, expected {expected_version!r}"
            )

    theme = payload.get("theme")
    if not isinstance(theme, dict):
        errors.append(f"--info theme is not an object: {theme!r}")
    else:
        if theme.get("mode") not in ("light", "dark", "system"):
            errors.append(f"--info theme.mode invalid: {theme.get('mode')!r}")
        if not _is_nonempty_str(theme.get("source")):
            errors.append(f"--info theme.source invalid: {theme.get('source')!r}")

    crash = payload.get("crash_log")
    if not isinstance(crash, dict):
        errors.append(f"--info crash_log is not an object: {crash!r}")
    else:
        for key in ("path", "native_path"):
            if not _is_nonempty_str(crash.get(key)):
                errors.append(f"--info crash_log.{key} invalid: {crash.get(key)!r}")
        for key in ("exists", "native_exists"):
            if not isinstance(crash.get(key), bool):
                errors.append(f"--info crash_log.{key} is not a bool: {crash.get(key)!r}")
        for key in ("size_bytes", "native_size_bytes"):
            if not _is_size(crash.get(key)):
                errors.append(
                    f"--info crash_log.{key} is not a non-negative int: {crash.get(key)!r}"
                )
    return errors


def check_cli_smoke(expected_version: str) -> list[str]:
    """Run headless CLI smoke checks (`--version`, `--batch --eval`, and `--info --json`).

    ``--info --json`` must exit 0 and print a payload that `validate_info_payload` accepts
    (versions, ``theme`` and ``crash_log``).
    """
    errors: list[str] = []
    env = _subprocess_env()

    for mod_name, expected_banner in (
        ("fijera", f"Fijera {expected_version}"),
        ("pyfiji", f"PyFiji {expected_version}"),
    ):
        ver_proc = subprocess.run(
            [sys.executable, "-m", mod_name, "--version"],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
        )
        if ver_proc.returncode != 0:
            errors.append(
                f"`python -m {mod_name} --version` exited {ver_proc.returncode}: "
                f"{ver_proc.stderr.strip()}"
            )
        elif ver_proc.stdout.strip() != expected_banner:
            errors.append(
                f"`python -m {mod_name} --version` printed {ver_proc.stdout.strip()!r}, "
                f"expected {expected_banner!r}"
            )

    batch_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "fijera",
            "--no-prefs",
            "--batch",
            "--eval",
            "print(1+2);",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if batch_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --batch --eval 'print(1+2);'` exited "
            f"{batch_proc.returncode}: {batch_proc.stderr.strip()}"
        )
    elif "3" not in [line.strip() for line in batch_proc.stdout.splitlines()]:
        errors.append(
            f"`--batch --eval` output did not contain '3': stdout={batch_proc.stdout!r}"
        )

    info_proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--info", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if info_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --info --json` exited "
            f"{info_proc.returncode}: {info_proc.stderr.strip()}"
        )
    else:
        try:
            payload = json.loads(info_proc.stdout)
        except json.JSONDecodeError as exc:
            errors.append(f"`--info --json` stdout is not valid JSON: {exc}")
        else:
            errors.extend(validate_info_payload(payload, expected_version))

    cite_proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--cite", "bibtex"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if cite_proc.returncode != 0:
        errors.append(
            f"`python -m fijera --no-prefs --cite bibtex` exited "
            f"{cite_proc.returncode}: {cite_proc.stderr.strip()}"
        )
    elif expected_version and expected_version not in cite_proc.stdout:
        errors.append(
            f"`--cite bibtex` output did not contain version {expected_version!r}: "
            f"stdout={cite_proc.stdout!r}"
        )

    return errors


def run_release_checks(
    *,
    wheel_path: pathlib.Path | None = None,
    dist_path: pathlib.Path | None = None,
) -> tuple[list[tuple[str, bool, str]], list[str]]:
    """Run all release checks and return ``(summary_rows, all_errors)``."""
    build_onefolder = _load_build_onefolder()
    summary: list[tuple[str, bool, str]] = []
    all_errors: list[str] = []

    def _record(label: str, errs: list[str], ok_detail: str) -> None:
        if errs:
            summary.append((label, False, "; ".join(errs)))
            all_errors.extend(f"[{label}] {e}" for e in errs)
        else:
            summary.append((label, True, ok_detail))

    ver_errs, version = check_version_consistency()
    _record(
        "version",
        ver_errs,
        f"{version} (pyproject.toml == fijera.__version__ == pyfiji.__version__)",
    )

    gov_errs = check_governance_and_licenses()
    _record(
        "licenses & governance",
        gov_errs,
        f"{len(REQUIRED_GOVERNANCE_AND_LICENSE_FILES)} required files present",
    )

    prereq_errs = check_onefolder_prereqs(build_onefolder)
    _record(
        "one-folder prerequisites",
        prereq_errs,
        "packaging/fijera.spec and packaging paths valid",
    )

    wf_errs = check_release_workflow()
    _record(
        "release workflow",
        wf_errs,
        ".github/workflows/release.yml verified (LF, 3-OS, wheel, one-folder, SHA256SUMS)",
    )

    import_errs = check_display_free_imports()
    _record(
        "display-free imports",
        import_errs,
        f"{len(PUBLIC_DISPLAY_FREE_MODULES)} public modules imported without PySide6",
    )

    cli_errs = check_cli_smoke(version)
    _record(
        "cli smoke",
        cli_errs,
        f"--version ('Fijera {version}' / 'PyFiji {version}') and --batch --eval ('3')",
    )

    if wheel_path is not None:
        wheel_errs = list(
            build_onefolder.verify_wheel(wheel_path, expected_version=version or None)
        )
        _record("wheel", wheel_errs, f"{wheel_path} verified")

    if dist_path is not None:
        dist_errs = list(build_onefolder.verify_bundle(dist_path))
        dist_errs += build_onefolder.find_missing_dependency_licenses(
            pathlib.Path(dist_path) / "fijera"
        )
        _record("one-folder dist", dist_errs, f"{dist_path} verified")

    return summary, all_errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Fijera pre-release verification gate."
    )
    parser.add_argument(
        "--wheel",
        type=pathlib.Path,
        default=None,
        help="optional path to a built .whl file to verify",
    )
    parser.add_argument(
        "--dist",
        type=pathlib.Path,
        default=None,
        help="optional path to a PyInstaller dist root (containing fijera/) to verify",
    )
    args = parser.parse_args(argv)

    summary, all_errors = run_release_checks(
        wheel_path=args.wheel,
        dist_path=args.dist,
    )

    passed = sum(1 for _, ok, _ in summary if ok)
    total = len(summary)
    for label, ok, detail in summary:
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {label}: {detail}")

    if all_errors:
        print(
            f"\nRelease check FAILED ({passed}/{total} checks passed):",
            file=sys.stderr,
        )
        for err in all_errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"\nRelease check PASSED ({passed}/{total} checks).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
