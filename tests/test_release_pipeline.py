"""Release pipeline workflow and pre-release gate verification tests (B16-1)."""
from __future__ import annotations

import importlib.util
import os
import pathlib
import re
import subprocess
import sys
import zipfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RELEASE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "release.yml"
RELEASE_CHECK_SCRIPT = REPO_ROOT / "packaging" / "release_check.py"


def _load_release_check():
    spec = importlib.util.spec_from_file_location("_test_release_check", RELEASE_CHECK_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _worktree_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONUTF8"}
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    return env


def _validate_release_yaml_structure(text: str) -> None:
    """Validate YAML structure with PyYAML when available plus deterministic stdlib checks."""
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None

    if yaml is not None:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict)
        assert "jobs" in parsed and isinstance(parsed["jobs"], dict)
        for job_name in ("verify", "build-dist", "build-onefolder", "github-release", "publish-pypi"):
            assert job_name in parsed["jobs"], f"missing job {job_name!r}"

    lines = text.splitlines()
    assert lines, "release.yml is empty"
    for idx, line in enumerate(lines, start=1):
        assert "\t" not in line, f"tab indentation in release.yml line {idx}: {line!r}"
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        assert indent % 2 == 0 or indent > 6, (
            f"unexpected odd top-level indentation ({indent}) at line {idx}: {line!r}"
        )

    top_keys = {
        line.split(":", 1)[0].strip()
        for line in lines
        if line and not line.startswith(" ") and not line.startswith("#") and ":" in line
    }
    assert {"name", "on", "permissions", "jobs"}.issubset(top_keys), (
        f"missing top-level YAML keys: {top_keys}"
    )

    job_keys = {
        line.strip().rstrip(":")
        for line in lines
        if line.startswith("  ") and not line.startswith("   ") and line.rstrip().endswith(":")
    }
    for expected_job in ("verify", "build-dist", "build-onefolder", "github-release", "publish-pypi"):
        assert expected_job in job_keys, f"missing job {expected_job!r} in {sorted(job_keys)}"


def _job_block(text: str, job_name: str) -> str:
    """Extract the YAML block for a single job under `jobs:`."""
    pattern = re.compile(rf"^  {re.escape(job_name)}:\n(.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)", re.M | re.S)
    match = pattern.search(text)
    assert match is not None, f"could not locate job block for {job_name!r}"
    return match.group(0)


def test_release_workflow_exists_uses_lf_and_has_expected_jobs_and_gates() -> None:
    assert RELEASE_WORKFLOW.is_file(), f"missing {RELEASE_WORKFLOW}"
    raw = RELEASE_WORKFLOW.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/release.yml must use LF line endings"
    text = raw.decode("utf-8")

    _validate_release_yaml_structure(text)

    # Minimal top-level permissions
    top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
    assert top_perms is not None
    assert "contents: read" in top_perms.group(1)
    assert "write" not in top_perms.group(1)

    # Core release pipeline job wiring & publish gates
    dist_blk = _job_block(text, "build-dist")
    assert "needs: verify" in dist_blk
    assert "verify_wheel" in dist_blk
    assert "verify_sdist" in dist_blk

    onefolder_blk = _job_block(text, "build-onefolder")
    assert "needs: verify" in onefolder_blk
    for os_label in ("windows-latest", "ubuntu-latest", "macos-latest"):
        assert os_label in onefolder_blk, f"build-onefolder missing {os_label}"

    gh_blk = _job_block(text, "github-release")
    assert "build-dist" in gh_blk and "build-onefolder" in gh_blk
    assert "startsWith(github.ref, 'refs/tags/v')" in gh_blk
    assert "contents: write" in gh_blk

    pypi_blk = _job_block(text, "publish-pypi")
    assert "github-release" in pypi_blk
    assert "environment: pypi" in pypi_blk
    assert "id-token: write" in pypi_blk
    assert "contents: write" not in pypi_blk


def test_github_release_notes_config_is_valid_yaml() -> None:
    cfg_path = REPO_ROOT / ".github" / "release.yml"
    assert cfg_path.is_file(), f"missing {cfg_path}"
    raw = cfg_path.read_bytes()
    assert b"\r\n" not in raw, ".github/release.yml must use LF line endings"
    text = raw.decode("utf-8")
    assert "\t" not in text
    assert "changelog:" in text
    assert "categories:" in text
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict) and "changelog" in parsed
        cats = parsed["changelog"]["categories"]
        assert isinstance(cats, list) and len(cats) >= 1


def test_release_check_workflow_helper_and_cli_gate(tmp_path: pathlib.Path) -> None:
    mod = _load_release_check()

    # Real workflow passes
    assert mod.check_release_workflow() == []

    # Missing file rejected
    missing_errs = mod.check_release_workflow(tmp_path / "missing.yml")
    assert missing_errs and "missing release workflow" in missing_errs[0]

    # CRLF rejected
    crlf_wf = tmp_path / "crlf.yml"
    crlf_wf.write_bytes(RELEASE_WORKFLOW.read_text(encoding="utf-8").replace("\n", "\r\n").encode("utf-8"))
    crlf_errs = mod.check_release_workflow(crlf_wf)
    assert any("LF line endings" in err for err in crlf_errs), crlf_errs

    # Missing required token rejected
    incomplete_wf = tmp_path / "incomplete.yml"
    incomplete_wf.write_text("name: Release\non: push\njobs:\n  build: {}\n", encoding="utf-8")
    tok_errs = mod.check_release_workflow(incomplete_wf)
    assert any("windows-latest" in err for err in tok_errs), tok_errs
    assert any("SHA256SUMS" in err for err in tok_errs), tok_errs

    # End-to-end `python packaging/release_check.py` exits 0
    proc = subprocess.run(
        [sys.executable, str(RELEASE_CHECK_SCRIPT)],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, f"stdout={proc.stdout!r}\nstderr={proc.stderr!r}"
    assert "[PASS] release workflow:" in proc.stdout
    assert "Release check PASSED" in proc.stdout


def _valid_info_payload(version: str = "1.2.3") -> dict:
    return {
        "fijera_version": version,
        "pyfiji_version": version,
        "theme": {"mode": "system", "source": "default"},
        "crash_log": {
            "path": "/tmp/crash.log",
            "exists": False,
            "size_bytes": 0,
            "native_path": "/tmp/native.log",
            "native_exists": True,
            "native_size_bytes": 12,
        },
        "acceleration": {
            "native_installed": False,
            "native_version": None,
            "native_api_version": None,
            "native_compatible": False,
            "native_disabled_by_env": False,
            "native_enabled": False,
            "macro_jit_disabled_by_env": False,
            "macro_jit_enabled": True,
        },
    }


def test_validate_info_payload_accepts_valid_and_live_output() -> None:
    import json

    mod = _load_release_check()
    assert mod.validate_info_payload(_valid_info_payload(), "1.2.3") == []

    proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--info", "--json"],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    import pyfiji

    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout)
    assert mod.validate_info_payload(payload, pyfiji.__version__) == []


@pytest.mark.parametrize(("api_version", "disabled"), [(1, False), (2, False), (2, True)])
def test_validate_info_payload_accepts_installed_acceleration(
    api_version: int, disabled: bool
) -> None:
    payload = _valid_info_payload()
    payload["acceleration"].update(
        native_installed=True,
        native_version="0.1.0",
        native_api_version=api_version,
        native_compatible=api_version >= 2,
        native_disabled_by_env=disabled,
        native_enabled=not disabled,
        macro_jit_disabled_by_env=disabled,
        macro_jit_enabled=not disabled,
    )
    assert _load_release_check().validate_info_payload(payload, "1.2.3") == []


def test_validate_info_payload_flags_bad_payloads() -> None:
    mod = _load_release_check()

    def bad(mutate) -> None:
        payload = _valid_info_payload()
        mutate(payload)
        assert mod.validate_info_payload(payload, "1.2.3")

    assert mod.validate_info_payload([], "1.2.3")
    assert mod.validate_info_payload(None, "1.2.3")
    bad(lambda p: p.update(fijera_version="9.9"))
    bad(lambda p: p.update(pyfiji_version="9.9"))
    bad(lambda p: p.pop("theme"))
    bad(lambda p: p["theme"].update(mode="purple"))
    bad(lambda p: p["theme"].update(source=""))
    bad(lambda p: p["theme"].pop("source"))
    bad(lambda p: p.pop("crash_log"))
    bad(lambda p: p["crash_log"].pop("exists"))
    bad(lambda p: p["crash_log"].pop("size_bytes"))
    bad(lambda p: p["crash_log"].update(path=""))
    bad(lambda p: p["crash_log"].update(native_path=""))
    bad(lambda p: p["crash_log"].update(exists=1))
    bad(lambda p: p["crash_log"].update(native_exists="yes"))
    bad(lambda p: p["crash_log"].update(size_bytes=True))
    bad(lambda p: p["crash_log"].update(size_bytes=-1))
    bad(lambda p: p["crash_log"].update(native_size_bytes=True))
    bad(lambda p: p["crash_log"].update(native_size_bytes=-5))
    bad(lambda p: p.pop("acceleration"))
    bad(lambda p: p["acceleration"].pop("native_version"))
    bad(lambda p: p["acceleration"].update(native_version=1))
    bad(lambda p: p["acceleration"].pop("native_api_version"))
    bad(lambda p: p["acceleration"].update(native_api_version=True))
    bad(lambda p: p["acceleration"].update(native_enabled=1))
    bad(lambda p: p["acceleration"].pop("macro_jit_enabled"))


@pytest.mark.parametrize(
    ("variant", "expected"),
    [
        ("valid", None),
        ("source", "contains source file: fijera_accel/_kernels.c"),
        ("no-init", "missing fijera_accel/__init__.py"),
        ("no-binary", "missing compiled fijera_accel/_kernels extension"),
        ("bad-version", "Version='wrong'"),
        ("bad-license", "License-Expression='MIT'"),
        ("no-license", "missing license file"),
    ],
)
def test_verify_accel_wheel(
    tmp_path: pathlib.Path, variant: str, expected: str | None
) -> None:
    mod = _load_release_check()
    project = mod.tomllib.loads(mod.ACCEL_PYPROJECT_PATH.read_text(encoding="utf-8"))["project"]
    dist = f"fijera_accel-{project['version']}.dist-info"
    wheel_path = tmp_path / "fijera_accel-test.whl"
    version = "wrong" if variant == "bad-version" else project["version"]
    license_expression = "MIT" if variant == "bad-license" else project["license"]
    with zipfile.ZipFile(wheel_path, "w") as wheel:
        wheel.writestr(
            f"{dist}/METADATA",
            f"Metadata-Version: 2.4\nName: fijera-accel\nVersion: {version}\n"
            f"License-Expression: {license_expression}\nLicense-File: LICENSE\n",
        )
        if variant != "no-init":
            wheel.writestr("fijera_accel/__init__.py", "HAS_NATIVE = True\n")
        if variant != "no-binary":
            wheel.writestr("fijera_accel/_kernels.cpython-313-x86_64-linux-gnu.so", b"\x7fELF")
        if variant != "no-license":
            wheel.writestr(f"{dist}/licenses/LICENSE", "license text")
        if variant == "source":
            wheel.writestr("fijera_accel/_kernels.c", "source")

    errors = mod.verify_accel_wheel(wheel_path)
    if expected is None:
        assert errors == []
    else:
        (error,) = errors
        assert expected in error
