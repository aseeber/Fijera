"""Release pipeline workflow and pre-release gate verification tests (B16-1)."""
from __future__ import annotations

import importlib.util
import io
import os
import pathlib
import re
import subprocess
import sys
import tarfile
import textwrap
import zipfile

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RELEASE_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "release.yml"
RELEASE_CHECK_SCRIPT = REPO_ROOT / "packaging" / "release_check.py"
RELEASE_JOBS = (
    "verify", "build-dist", "build-accel-sdist", "build-accel-wheels",
    "build-onefolder", "github-release", "publish-pypi", "publish-pypi-accel",
)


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
        for job_name in RELEASE_JOBS:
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
    for expected_job in RELEASE_JOBS:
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
    assert "--artifacts-only --wheel dist/fijera-*.whl --sdist dist/fijera-*.tar.gz" in dist_blk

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


def test_release_requires_same_commit_gates_and_regressions() -> None:
    verify = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), "verify")
    assert "actions: read" in verify
    assert "GH_TOKEN: ${{ github.token }}" in verify
    assert "startsWith(github.ref, 'refs/tags/v')" in verify and "inputs.dry_run" in verify
    assert "ci.yml ij-conformance.yml" in verify
    assert "TAG_SHA: ${{ github.sha }}" in verify
    assert "gh api" in verify and "head_sha=${TAG_SHA}" in verify
    assert 'select(.event == "push" or .event == "workflow_dispatch")' in verify
    assert r'"\(.head_sha) \(.status) \(.conclusion)"' in verify
    assert ".workflow_runs[0]" not in verify
    assert '!= "$TAG_SHA completed success"' in verify
    for suite in (
        "macro_jit", "scientific_workflows_e2e", "colocalization_b38", "ome_roundtrip_w9",
        "batch_cli", "doctor_debugger", "doctor_diagnostics_edges", "release_pipeline", "crossplat_ci",
    ):
        assert f"tests/test_{suite}.py" in verify


def test_accelerator_artifacts_are_tested_checksummed_attested_and_published() -> None:
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    sdist = _job_block(text, "build-accel-sdist")
    wheels = _job_block(text, "build-accel-wheels")
    for job in (sdist, wheels):
        assert "needs: [verify, build-dist]" in job
        assert "name: dist-packages" in job
        assert "fijera_accel.HAS_NATIVE and fijera_accel.API_VERSION >= 2" in job
        assert "tests/test_fijera_accel.py" in job
    assert "--artifacts-only --accel-sdist dist-accel-sdist/fijera_accel-*.tar.gz" in sdist
    assert "pip install --no-binary fijera-accel" in sdist
    assert 'pytest -q "${GITHUB_WORKSPACE}/tests/test_fijera_accel.py"' in sdist
    assert "package-dir: packages/fijera-accel" in wheels
    assert "output-dir: dist-accel-wheels" in wheels
    assert "for wheel in dist-accel-wheels/*.whl" in wheels
    assert '--artifacts-only --accel-wheel "$wheel"' in wheels
    assert "for abi in cp310 cp311 cp312 cp313" in wheels

    release = _job_block(text, "github-release")
    assert "needs: [build-dist, build-accel-sdist, build-accel-wheels, build-onefolder]" in release
    for path in ("dist-accel-sdist/fijera_accel-*.tar.gz", "dist-accel-wheels-*/*.whl"):
        assert release.index(f"cp downloaded-artifacts/{path} release-upload/") < release.index("sha256sum --")
    subjects = release.split("subject-path: |")[1].split("- name:")[0]
    for suffix in ("whl", "tar.gz", "zip"):
        assert f"release-upload/*.{suffix}" in subjects

    publish = _job_block(text, "publish-pypi-accel")
    assert "needs: [build-accel-sdist, build-accel-wheels, github-release]" in publish
    assert "environment: pypi-accel" in publish
    assert "id-token: write" in publish and "contents: write" not in publish
    assert "pattern: dist-accel-*" in publish and "merge-multiple: true" in publish
    assert "packages-dir: dist-accel/" in publish
    for line in _job_block(text, "publish-pypi").splitlines():
        if line.strip().startswith(("if:", "uses: pypa/")):
            assert line in publish


def test_accel_wheel_staging_keeps_inputs_inside_package(tmp_path: pathlib.Path) -> None:
    """Exercise the actual staging step without a Docker mount or platform build."""
    job = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), "build-accel-wheels")
    step = job.split("id: stage\n")[1].split("\n      - name:")[0]
    assert "shell: python" in step
    stage = textwrap.dedent(step.split("run: |\n")[1])
    wheel = "fijera-0.7.0-py3-none-any.whl"
    package = pathlib.Path("packages/fijera-accel")
    test_path = pathlib.Path("tests/test_fijera_accel.py")
    inputs = [test_path, *(package / name for name in ("MANIFEST.in", "pyproject.toml", "setup.py"))]
    for path in [*inputs, pathlib.Path("dist") / wheel]:
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / path).write_text(path.name, encoding="utf-8")
    subprocess.run(
        [sys.executable, "-I", "-c", stage], cwd=tmp_path,
        env={**os.environ, "GITHUB_OUTPUT": "output.txt"}, check=True, timeout=30,
    )
    staged = tmp_path / package / "wheel-tests"
    for path in [*inputs, pathlib.Path(wheel)]:
        assert (staged / path).read_text(encoding="utf-8") == path.name
    assert (tmp_path / "output.txt").read_text(encoding="utf-8").strip() == f"core_wheel={wheel}"
    command = job.split("CIBW_TEST_COMMAND:")[1].split("\n      - name:")[0]
    assert 'pip install "{package}/wheel-tests/${{ steps.stage.outputs.core_wheel }}"' in command
    assert f'pytest -q "{{package}}/wheel-tests/{test_path.as_posix()}"' in command


@pytest.mark.parametrize("suffix", ["zip", "tar.gz"])
def test_onefolder_archive_must_preserve_the_verified_manifest(
    tmp_path: pathlib.Path, suffix: str,
) -> None:
    job = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), "build-onefolder")
    archive_step = job.split('python - "release-artifacts"')[1]
    script = textwrap.dedent(archive_step.split("<<'PY'\n")[1].split("\n          PY")[0])
    member = "fijera/_internal/pyfiji/licenses/LGPL-SOURCE-MANIFEST.txt"
    manifest = tmp_path / "dist" / member
    manifest.parent.mkdir(parents=True)
    manifest.write_bytes(b"verified offer")
    archive = tmp_path / f"fijera.{suffix}"
    if suffix == "zip":
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.write(manifest, member)
    else:
        with tarfile.open(archive, "w:gz") as bundle:
            bundle.add(manifest, arcname=member)

    command = [sys.executable, "-I", "-c", script, ".", archive.name]
    subprocess.run(command, cwd=tmp_path, check=True, timeout=30)
    assert archive.name in (tmp_path / "SHA256SUMS.txt").read_text(encoding="utf-8")
    manifest.write_bytes(b"different offer")
    result = subprocess.run(command, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0 and member in result.stderr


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


def _workflow_errors(tmp_path, text):
    path = tmp_path / "release.yml"
    path.write_text(text, encoding="utf-8", newline="\n")
    return _load_release_check().check_release_workflow(path)


def _assert_job_rejected(tmp_path, job, original, replacement, expected=""):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    block = _job_block(text, job)
    assert original in block
    mutated = text.replace(block, block.replace(original, replacement, 1))
    errors = _workflow_errors(tmp_path, mutated)
    assert any(f" {job}: " in error and expected in error for error in errors), errors


@pytest.mark.parametrize("job", RELEASE_JOBS)
def test_release_check_rejects_disabled_job(tmp_path, job):
    block = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), job)
    guard = re.search(r"^    if: .*", block, re.M)
    if guard:
        _assert_job_rejected(tmp_path, job, guard[0], "    if: false", "job-level if")
    else:
        _assert_job_rejected(tmp_path, job, "    name:", "    if: false\n    name:", "job-level if")


@pytest.mark.parametrize("job", ["publish-pypi", "publish-pypi-accel"])
def test_release_check_rejects_modified_pypi_guard(tmp_path, job):
    condition = "vars.ENABLE_PYPI_PUBLISH == 'true'"
    _assert_job_rejected(tmp_path, job, condition, condition + " && false", "job-level if")


@pytest.mark.parametrize("job", ["build-accel-wheels", "build-onefolder"])
@pytest.mark.parametrize("replacement", ["fail-fast: true", ""])
def test_release_check_requires_complete_matrix_runs(tmp_path, job, replacement):
    _assert_job_rejected(tmp_path, job, "fail-fast: false", replacement, "fail-fast")


@pytest.mark.parametrize("job", ["publish-pypi", "publish-pypi-accel"])
def test_release_check_rejects_missing_pypi_publish_step(tmp_path, job):
    block = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), job)
    steps = re.split(r"(?m)(?=^      - )", block)
    (publish,) = [step for step in steps if "uses: pypa/gh-action-pypi-publish@" in step]
    _assert_job_rejected(tmp_path, job, publish, "", "pypa/gh-action-pypi-publish")


@pytest.mark.parametrize("job", ["publish-pypi", "publish-pypi-accel"])
@pytest.mark.parametrize("override", ["if: false", "continue-on-error: true"])
def test_release_check_requires_blocking_pypi_publish_step(tmp_path, job, override):
    action = "uses: pypa/gh-action-pypi-publish@"
    _assert_job_rejected(tmp_path, job, action, f"{override}\n        {action}", "pypa/gh-action-pypi-publish")


@pytest.mark.parametrize(("job", "original", "replacement"), [
    ("publish-pypi", "uses: pypa/gh-action-pypi-publish@",
     "with:\n          packages-dir: dist-accel/\n        uses: pypa/gh-action-pypi-publish@"),
    ("publish-pypi", "uses: pypa/gh-action-pypi-publish@",
     "with: {packages-dir: dist-accel/}\n        uses: pypa/gh-action-pypi-publish@"),
    ("publish-pypi-accel", "packages-dir: dist-accel/", "packages-dir: dist/"),
    ("publish-pypi-accel", "          packages-dir: dist-accel/\n", ""),
])
def test_release_check_requires_correct_pypi_packages_dir(tmp_path, job, original, replacement):
    _assert_job_rejected(tmp_path, job, original, replacement, "packages-dir")


@pytest.mark.parametrize(("job", "original", "replacement"), [
    ("publish-pypi-accel", "          skip-existing: true\n", ""),
    ("publish-pypi", "uses: pypa/gh-action-pypi-publish@",
     "with:\n          packages-dir: dist/\n          skip-existing: true\n        uses: pypa/gh-action-pypi-publish@"),
])
def test_release_check_enforces_pypi_skip_existing_policy(tmp_path, job, original, replacement):
    _assert_job_rejected(tmp_path, job, original, replacement, "skip-existing")


@pytest.mark.parametrize("replacement", [
    "", 'CIBW_TEST_COMMAND: ""', "CIBW_TEST_COMMAND: echo pytest",
    "CIBW_TEST_COMMAND: python -m pip install pytest",
])
def test_release_check_requires_wheel_tests(tmp_path, replacement):
    job = "build-accel-wheels"
    block = _job_block(RELEASE_WORKFLOW.read_text(encoding="utf-8"), job)
    command = re.search(r"CIBW_TEST_COMMAND: .*(?:\n            .*)*", block)
    assert command is not None
    _assert_job_rejected(tmp_path, job, command[0], replacement, "CIBW_TEST_COMMAND")


@pytest.mark.parametrize("pattern", [
    "cp310-*", "cp311-*", "cp312-*", "cp313-*", "*",
    "*-manylinux_x86_64", "cp31?-macosx_arm64", "cp31[02]-macosx_x86_64", "*-win_amd64",
])
def test_release_check_rejects_skipping_required_wheels(tmp_path, pattern):
    _assert_job_rejected(
        tmp_path, "build-accel-wheels", 'CIBW_SKIP: "', f'CIBW_SKIP: "{pattern} ', f"CIBW_SKIP {pattern}",
    )


@pytest.mark.parametrize("env", [
    'env:\n      CIBW_TEST_SKIP: "cp311-*"',
    'env:\n        CIBW_TEST_SKIP: "cp311-*"',
    "env: {OTHER: 'a, b # literal', CIBW_TEST_SKIP: 'cp311-*'} # comment",
])
def test_release_check_rejects_skipping_wheel_tests_at_job_level(tmp_path, env):
    _assert_job_rejected(
        tmp_path, "build-accel-wheels", "    steps:",
        f"    {env}\n    steps:", "CIBW_TEST_SKIP cp311-*",
    )


@pytest.mark.parametrize("key", ["CIBW_SKIP", "CIBW_TEST_SKIP"])
@pytest.mark.parametrize(("selector", "excluded"), [
    ('"cp{310,311}-*"', "cp311-*"),
    ("'cp{310,311}-*'", "cp310-*"),
    ('"cp{3{10,11}}-*"', "cp310-*"),
    ('"pp* cp{3{08,09},313}-{win32,win_amd64}"', "cp313-win_amd64"),
    ('"cp{308..312..2}-macosx_arm64"', "cp312-macosx_arm64"),
])
def test_release_check_expands_wheel_skip_patterns(tmp_path, key, selector, excluded):
    _assert_job_rejected(
        tmp_path, "build-accel-wheels", 'CIBW_SKIP: "*-win32 *-manylinux_i686 *-musllinux_*"',
        f"{key}: {selector}", f"{key} {excluded} excludes required target",
    )


@pytest.mark.parametrize("key", ["CIBW_SKIP", "CIBW_TEST_SKIP"])
def test_release_check_rejects_inherited_workflow_skip(tmp_path, key):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    # Let the workflow setting reach the builder even for keys it normally overrides.
    text = re.sub(rf"(?m)^          {key}: .*\n", "", text)
    errors = _workflow_errors(tmp_path, f'env:\n  {key}: "cp311-*"\n' + text)
    assert any(f"build-accel-wheels: {key} cp311-* excludes required target" in e for e in errors), errors


@pytest.mark.parametrize("env", [
    'env: {"CIBW_TEST_SKIP": "cp311-*"}',
    'env:\n    CIBW_TEST_SKIP: "cp311-*"',
    'env:\n  # settings\n\n   OTHER: value\n   CIBW_TEST_SKIP: "cp311-*"',
])
def test_release_check_rejects_workflow_test_skip_across_yaml_styles(tmp_path, env):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    errors = _workflow_errors(tmp_path, env + "\n" + text)
    assert any("build-accel-wheels: CIBW_TEST_SKIP cp311-* excludes required target" in e for e in errors), errors


@pytest.mark.parametrize("env", [
    '{"CIBW_SKIP": "cp{310,311}-*"}',
    """{CIBW_TEST_SKIP: 'cp39-*', CIBW_SKIP: "cp{310,311}-*"}""",
])
def test_release_check_rejects_inline_step_skip(tmp_path, env):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    # Inherit valid build and test settings so only the inline skip can fail the gate.
    text, count = re.subn(
        r"(?m)^        env:\n          CIBW_BUILD: .*(?:\n          .*)*",
        f"        env: {env}", text,
    )
    assert count == 1
    defaults = 'env:\n  CIBW_BUILD: "cp310-* cp311-* cp312-* cp313-*"\n  CIBW_TEST_COMMAND: pytest\n'
    errors = _workflow_errors(tmp_path, defaults + text)
    for abi in ("cp310", "cp311"):
        assert any(f"build-accel-wheels: CIBW_SKIP {abi}-* excludes required target" in e for e in errors), errors
    assert all("CIBW_SKIP" in error for error in errors), errors


@pytest.mark.parametrize("strategy", [
    "strategy:\n        fail-fast: false\n        matrix:\n            os: [ubuntu-latest, macos-latest, windows-latest]",
    "strategy: {matrix: {os: [ubuntu-latest, macos-latest, windows-latest], exclude: []}, fail-fast: false}",
])
def test_release_check_accepts_nested_flow_and_indented_mappings(tmp_path, strategy):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    original = "strategy:\n      fail-fast: false\n      matrix:\n        os: [ubuntu-latest, macos-latest, windows-latest]"
    permissions = "      contents: read\n      actions: read"
    assert original in text and permissions in text
    text = text.replace(original, strategy).replace(permissions, "        contents: read\n        actions: read")
    assert _workflow_errors(tmp_path, text) == []


def test_release_check_uses_most_specific_wheel_env(tmp_path):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    text = 'env:\n  CIBW_TEST_SKIP: "cp310-*"\n  CIBW_SKIP: "cp311-*"\n' + text
    text = text.replace(
        "  build-accel-wheels:\n",
        '  build-accel-wheels:\n    env:\n      CIBW_TEST_SKIP: ""\n      CIBW_SKIP: "cp312-*"\n',
    )
    assert _workflow_errors(tmp_path, text) == []


def test_release_check_accepts_inherited_wheel_build_and_test_settings(tmp_path):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    text, count = re.subn(r"(?m)^          CIBW_(BUILD|TEST_COMMAND): .*(?:\n            .*)*", "", text)
    assert count == 2
    workflow_env = """\
env:
  CIBW_BUILD: "cp{3{10,11},312}-* cp313-*"
  CIBW_TEST_COMMAND: python -I -m pytest
  CIBW_TEST_SKIP: "cp{38,39}-{win_amd64,macosx_*}"
  CIBW_ARCHS_MACOS: "arm64 x86_64"
"""
    assert _workflow_errors(tmp_path, workflow_env + text) == []


def test_release_check_expands_wheel_build_patterns(tmp_path):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    original = "cp310-* cp311-* cp312-* cp313-*"
    assert original in text
    assert _workflow_errors(tmp_path, text.replace(original, "cp{310,311,312,313}-*")) == []
    errors = _workflow_errors(tmp_path, text.replace(original, "cp{310,311}-* cp{311,313}-*"))
    assert any("CIBW_BUILD missing cp312-*" in error for error in errors), errors


@pytest.mark.parametrize("pattern", [
    "cp{310,311-*", "cp310}-*", "cp{310}-*", "{" * 40 + "a,b" + "}" * 40,
    "{a,b}" * 20, "cp{1..999999999}-*",
])
def test_release_check_rejects_invalid_or_excessive_braces(tmp_path, pattern):
    _assert_job_rejected(
        tmp_path, "build-accel-wheels", 'CIBW_SKIP: "', f'CIBW_SKIP: "{pattern} ', "CIBW_SKIP invalid selector",
    )


@pytest.mark.parametrize(("key", "archs"), [
    ("CIBW_ARCHS", "auto32"),
    ("CIBW_ARCHS_LINUX", "aarch64"),
    ("CIBW_ARCHS_MACOS", "arm64"),
    ("CIBW_ARCHS_WINDOWS", "x86"),
])
def test_release_check_rejects_inherited_archs_missing_required_wheels(tmp_path, key, archs):
    text = RELEASE_WORKFLOW.read_text(encoding="utf-8")
    errors = _workflow_errors(tmp_path, f'env:\n  {key}: "{archs}"\n' + text)
    assert any(f"build-accel-wheels: {key} " in error for error in errors), errors


@pytest.mark.parametrize(("job", "original", "replacement"), [
    ("verify", "actions: read", "# actions: read"),
    ("verify", "    name:", "    if: always()\n    name:"),
    ("verify", "    name:", '    "if": false\n    name:'),
    ("publish-pypi", "    name:", "    if: false\n    name:"),
    ("verify", "shell: bash", "continue-on-error: true\n        shell: bash"),
    ("verify", "run: |\n          python packaging/release_check.py",
     "continue-on-error: true\n        run: |\n          python packaging/release_check.py"),
    ("verify", "if: ${{ startsWith(github.ref, 'refs/tags/v')", "if: ${{ false"),
    ("verify", "ci.yml ij-conformance.yml", "ci.yml"),
    ("verify", '.event == "push"', '.event == "pull_request"'),
    ("verify", "completed success", "completed failure"),
    ("build-dist", "twine check dist/*", "echo skipped"),
    ("build-dist", "--sdist dist/fijera-*.tar.gz", ""),
    ("build-accel-sdist", "--sdist packages/fijera-accel", "--sdist ."),
    ("build-accel-sdist", "--accel-sdist", "--sdist"),
    ("build-accel-sdist", '"${GITHUB_WORKSPACE}"/dist-accel-sdist/fijera_accel-*.tar.gz', "fijera-accel"),
    ("build-accel-sdist", "tests/test_fijera_accel.py", "tests/test_other.py"),
    ("build-accel-wheels", "[ubuntu-latest, macos-latest, windows-latest]", "[windows-latest]"),
    ("build-accel-wheels", "matrix:\n", "matrix:\n        exclude: [{os: ubuntu-latest}]\n"),
    ("build-accel-wheels", "cp311-* ", ""),
    ("build-accel-wheels", "uses: pypa/cibuildwheel@", "uses: example/action@"),
    ("build-accel-wheels", "shell: bash", "continue-on-error: true\n        shell: bash"),
    ("build-accel-wheels", "shell: bash", "if: false\n        shell: bash"),
    ("build-accel-wheels", 'python packaging/release_check.py --artifacts-only --accel-wheel "$wheel"',
     'echo "verify_accel_wheel"'),
    ("build-accel-wheels",
     '  python packaging/release_check.py --artifacts-only --accel-wheel "$wheel"\n          done',
     '  :\n          done\n          python packaging/release_check.py --artifacts-only --accel-wheel "$wheel"'),
    ("build-accel-wheels", "win_amd64", "win32"),
    ("build-accel-wheels", "${abi}-${abi}-${platform}", "${abi}-${abi}-*"),
    ("build-onefolder", "          - macos-latest", ""),
    ("build-onefolder", 'rglob("LGPL-SOURCE-MANIFEST.txt")', 'rglob("other.txt")'),
    ("build-onefolder", 'raise SystemExit(f"{archive_name} does not preserve', 'print(f"{archive_name} does not preserve'),
    ("github-release", "build-accel-wheels, build-onefolder]", "build-onefolder]"),
    ("github-release", "inputs.dry_run", "false"),
    ("github-release", "name: Publish GitHub Release",
     "name: Publish GitHub Release\n        continue-on-error: true"),
    ("github-release", "sha256sum -- * > SHA256SUMS.txt", "touch SHA256SUMS.txt"),
    ("publish-pypi", "- github-release", "- build-dist"),
    ("publish-pypi", "id-token: write", "id-token: read"),
    ("publish-pypi-accel", "needs: [build-accel-sdist, build-accel-wheels, github-release]", "needs: verify"),
    ("publish-pypi-accel", "build-accel-sdist, ", ""),
    ("publish-pypi-accel", "build-accel-wheels, ", ""),
    ("publish-pypi-accel", ", github-release]", "]"),
    ("publish-pypi-accel", "environment: pypi-accel", "environment: pypi"),
    ("publish-pypi-accel", "id-token: write", "id-token: read"),
])
def test_release_check_rejects_broken_job(tmp_path, job, original, replacement):
    _assert_job_rejected(tmp_path, job, original, replacement)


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

    # Missing jobs rejected
    incomplete_wf = tmp_path / "incomplete.yml"
    incomplete_wf.write_text("name: Release\non: push\njobs:\n  build: {}\n", encoding="utf-8")
    errors = mod.check_release_workflow(incomplete_wf)
    for job in RELEASE_JOBS:
        assert any(err.endswith(f"missing release job {job}") for err in errors), errors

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
            "native_partial_legacy": False,
            "native_mode": "unavailable",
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


@pytest.mark.parametrize(
    ("api_version", "disabled", "mode"),
    [
        (0, False, "incompatible"),
        (1, False, "legacy_partial"),
        (1, True, "disabled"),
        (2, False, "full"),
        (2, True, "disabled"),
    ],
)
def test_validate_info_payload_accepts_installed_acceleration(
    api_version: int, disabled: bool, mode: str
) -> None:
    payload = _valid_info_payload()
    payload["acceleration"].update(
        native_installed=True,
        native_version="0.1.0",
        native_api_version=api_version,
        native_compatible=api_version >= 2,
        native_disabled_by_env=disabled,
        native_enabled=api_version >= 2 and not disabled,
        native_partial_legacy=api_version == 1 and not disabled,
        native_mode=mode,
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
    bad(lambda p: p["acceleration"].pop("native_partial_legacy"))
    bad(lambda p: p["acceleration"].update(native_partial_legacy=0))
    bad(lambda p: p["acceleration"].pop("native_mode"))
    bad(lambda p: p["acceleration"].update(native_mode=[]))
    bad(lambda p: p["acceleration"].update(native_mode="partial"))
    bad(lambda p: p["acceleration"].update(native_mode="legacy_partial"))
    bad(lambda p: p["acceleration"].update(native_mode="full"))
    bad(lambda p: p["acceleration"].pop("macro_jit_enabled"))


def _make_accel_sdist(
    tmp_path: pathlib.Path, *, omit: str | None = None, extra: str | None = None
) -> pathlib.Path:
    package = REPO_ROOT / "packages/fijera-accel"
    names = [
        "pyproject.toml", "setup.py", "MANIFEST.in", "LICENSE",
        "src/fijera_accel/__init__.py", "src/fijera_accel/_kernels.h",
    ]
    names.extend(
        path.relative_to(package).as_posix() for path in (package / "src/fijera_accel").glob("*.c")
    )
    if extra:
        names.append(extra)
    root = "fijera_accel-0.2.0"
    path = tmp_path / f"{root}.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        for name in names:
            if name != omit:
                member = tarfile.TarInfo(f"{root}/{name}")
                member.size = 1
                archive.addfile(member, io.BytesIO(b"x"))
    return path


def test_verify_accel_sdist_requires_the_complete_build_tree(tmp_path: pathlib.Path) -> None:
    mod = _load_release_check()
    assert mod.verify_accel_sdist(_make_accel_sdist(tmp_path)) == []
    assert len([name for name in mod.REQUIRED_ACCEL_SDIST_FILES if name.endswith(".c")]) == 9
    for name in mod.REQUIRED_ACCEL_SDIST_FILES:
        errors = mod.verify_accel_sdist(_make_accel_sdist(tmp_path, omit=name))
        assert errors == [f"accelerator sdist missing required entry: {name}"]


@pytest.mark.parametrize(
    "extra",
    [
        ".scratch/log", "src/.codex/config", "AGENTS.md", "hel1.tif",
        "src/fijera_accel/_kernels.cp312-win_amd64.pyd", "lib/foo.so", "build/foo.o", "../setup.py",
    ],
)
def test_verify_accel_sdist_rejects_unwanted_files(tmp_path: pathlib.Path, extra: str) -> None:
    errors = _load_release_check().verify_accel_sdist(_make_accel_sdist(tmp_path, extra=extra))
    assert len(errors) == 1 and extra in errors[0]


def test_verify_accel_sdist_missing_or_corrupt(tmp_path: pathlib.Path) -> None:
    mod = _load_release_check()
    path = tmp_path / "broken.tar.gz"
    assert "missing accelerator sdist" in mod.verify_accel_sdist(path)[0]
    path.write_bytes(b"not a tarball")
    assert "invalid accelerator sdist archive" in mod.verify_accel_sdist(path)[0]
    raw_tar = tmp_path / "wrong.tar"
    with tarfile.open(raw_tar, "w"):
        pass
    assert ".tar.gz" in mod.verify_accel_sdist(raw_tar)[0]


def test_artifacts_only_checks_just_the_requested_distributions(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str],
) -> None:
    mod = _load_release_check()
    for check in (
        "check_version_consistency", "check_governance_and_licenses", "check_onefolder_prereqs",
        "check_release_workflow", "check_display_free_imports", "check_cli_smoke",
    ):
        monkeypatch.setattr(mod, check, pytest.fail)
    sdist = _make_accel_sdist(tmp_path)
    assert mod.main(["--artifacts-only", "--accel-sdist", str(sdist)]) == 0
    stdout = capsys.readouterr().out
    assert "[PASS] accelerator sdist:" in stdout and "1/1 checks" in stdout
    with pytest.raises(SystemExit, match="2"):
        mod.main(["--artifacts-only"])

    # Even core wheel verification must use project metadata without importing pyfiji.
    build = mod._load_build_onefolder()
    monkeypatch.setattr(build, "_current_package_version", pytest.fail)
    monkeypatch.setattr(mod, "_load_build_onefolder", lambda: build)
    wheel = tmp_path / "empty.whl"
    with zipfile.ZipFile(wheel, "w"):
        pass
    _make_accel_sdist(tmp_path, omit="setup.py")
    assert mod.main([
        "--artifacts-only", "--wheel", str(wheel), "--sdist", str(tmp_path / "missing.tar.gz"),
        "--accel-wheel", str(wheel), "--accel-sdist", str(sdist), "--dist", str(tmp_path),
    ]) == 1
    result = capsys.readouterr()
    assert "0/5 checks passed" in result.err
    for label in ("wheel", "sdist", "accelerator wheel", "accelerator sdist", "one-folder dist"):
        assert f"[FAIL] {label}:" in result.out
    assert "missing required entry: setup.py" in result.err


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
