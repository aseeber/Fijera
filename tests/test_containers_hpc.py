"""Tests for headless containers, split conda recipe, CI workflow, and HPC recipes (M3C)."""
from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest
import tifffile

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"

M3C_DELIVERABLES = (
    "packaging/docker/Dockerfile",
    "packaging/apptainer/fijera.def",
    "packaging/conda-recipe/meta.yaml",
    ".github/workflows/containers.yml",
    "examples/hpc/Snakefile",
    "examples/hpc/config.yaml",
    "examples/hpc/main.nf",
    "examples/hpc/nextflow.config",
    "examples/hpc/submit_fijera.sbatch",
    "docs/hpc-containers.md",
)


def _read_lf_text(rel_path: str) -> str:
    path = REPO_ROOT / rel_path
    assert path.is_file(), f"missing deliverable: {rel_path}"
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{rel_path} must use LF line endings"
    return raw.decode("utf-8")


def _split_dockerfile_stages(text: str) -> dict[str, str]:
    stages: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        m = re.match(r"^\s*FROM\s+\S+\s+AS\s+([A-Za-z0-9_-]+)\s*$", line, re.IGNORECASE)
        if m:
            current = m.group(1)
            stages[current] = [line]
        elif current is not None:
            stages[current].append(line)
    return {name: "\n".join(lines) for name, lines in stages.items()}


def _split_apptainer_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in text.splitlines():
        m = re.match(r"^%([a-z]+)\s*$", line)
        if m:
            current = m.group(1)
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return {name: "\n".join(lines) for name, lines in sections.items()}


def _render_conda_meta_for_yaml(text: str) -> str:
    """Substitute Jinja2 expressions in meta.yaml so YAML structure can be parsed."""
    rendered = re.sub(r"\{%-?\s*set\s+.*?%\}\n?", "", text)
    replacements = {
        "{{ name|lower }}": "fijera",
        "{{ name }}": "fijera",
        "{{ name[0] }}": "f",
        "{{ version }}": "0.7.0",
        "{{ PYTHON }}": "python",
        "{{ pin_subpackage('fijera-headless', exact=True) }}": "fijera-headless ==0.7.0",
    }
    for token, value in replacements.items():
        rendered = rendered.replace(token, value)
    return rendered


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    src_str = str(SRC_ROOT)
    existing = env.get("PYTHONPATH", "")
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


@pytest.mark.parametrize("rel_path", M3C_DELIVERABLES)
def test_m3c_deliverables_exist_and_use_lf(rel_path: str) -> None:
    text = _read_lf_text(rel_path)
    assert text.strip(), f"{rel_path} must not be empty"


def test_dockerfile_multistage_headless_zero_qt_and_gui_offscreen() -> None:
    text = _read_lf_text("packaging/docker/Dockerfile")
    stages = _split_dockerfile_stages(text)
    assert list(stages.keys()) == ["builder", "headless", "gui-offscreen"]

    builder = stages["builder"]
    assert "FROM python:3.12-slim AS builder" in builder
    assert ".[codecs,formats]" in builder

    headless = stages["headless"]
    assert "FROM python:3.12-slim AS headless" in headless
    assert "COPY --from=builder /opt/venv /opt/venv" in headless
    assert "USER fijera" in headless
    assert 'ENTRYPOINT ["fijera"]' in headless
    assert "fijera --info --json" in headless or "fijera --no-prefs --info --json" in headless
    assert "PySide6" in headless and "is None" in headless

    # Headless & builder stages must never install Qt or X11 runtime libraries.
    for forbidden in (
        "fijera[gui]",
        "[gui]",
        "libegl1",
        "libxkbcommon0",
        "libdbus-1-3",
        "libfontconfig1",
        "libglib2.0-0",
        "fonts-liberation",
        "QT_QPA_PLATFORM",
    ):
        assert forbidden not in builder, f"builder stage must not reference {forbidden!r}"
        assert forbidden not in headless, f"headless stage must not reference {forbidden!r}"

    gui_offscreen = stages["gui-offscreen"]
    assert "FROM headless AS gui-offscreen" in gui_offscreen
    assert "[gui]" in gui_offscreen
    for pkg in (
        "libegl1",
        "libxkbcommon0",
        "libdbus-1-3",
        "libfontconfig1",
        "libglib2.0-0",
        "fonts-liberation",
    ):
        assert pkg in gui_offscreen, f"gui-offscreen stage missing {pkg!r}"
    assert "ENV QT_QPA_PLATFORM=offscreen" in gui_offscreen
    assert gui_offscreen.rstrip().splitlines()[-3:]  # non-root USER after root install
    assert gui_offscreen.rfind("USER fijera") > gui_offscreen.find("USER root")


def test_apptainer_definition_sections_and_headless_contract() -> None:
    text = _read_lf_text("packaging/apptainer/fijera.def")
    assert re.search(r"(?m)^Bootstrap:\s*docker\s*$", text)
    assert re.search(r"(?m)^From:\s*python:3\.12-slim\s*$", text)

    sections = _split_apptainer_sections(text)
    for req in ("labels", "environment", "setup", "post", "test", "runscript"):
        assert req in sections, f"fijera.def missing %{req} section"

    assert "[codecs,formats]" in sections["post"]
    assert "[gui]" not in sections["post"]
    assert "fijera --version" in sections["test"]
    assert "--info --json" in sections["test"]
    assert "PySide6" in sections["test"] and "is None" in sections["test"]
    assert 'exec fijera "$@"' in sections["runscript"]


def test_conda_meta_yaml_split_outputs_and_brand_pins() -> None:
    text = _read_lf_text("packaging/conda-recipe/meta.yaml")
    for token in ('{% set name = "fijera" %}', '{% set version = "0.7.0" %}', "Fijera"):
        assert token in text

    assert "\t" not in text, "meta.yaml must not contain tab indentation"
    rendered = _render_conda_meta_for_yaml(text)
    assert "{{" not in rendered and "{%" not in rendered, f"unrendered Jinja2 in: {rendered}"

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None

    if yaml is not None:
        data = yaml.safe_load(rendered)
        assert isinstance(data, dict)
        assert data["package"]["name"] == "fijera"
        assert str(data["package"]["version"]) == "0.7.0"
        outputs = {out["name"]: out for out in data["outputs"]}
        assert set(outputs.keys()) == {"fijera-headless", "fijera"}

        headless = outputs["fijera-headless"]
        assert headless["build"]["noarch"] == "python"
        assert all("pyside6" not in str(dep).lower() for dep in headless["requirements"]["run"])
        assert "fijera.api" in headless["test"]["imports"]
        assert any("--info --json" in cmd for cmd in headless["test"]["commands"])
        assert any("PySide6" in cmd and "is None" in cmd for cmd in headless["test"]["commands"])

        meta_pkg = outputs["fijera"]
        run_deps = [str(dep) for dep in meta_pkg["requirements"]["run"]]
        assert any(dep.startswith("fijera-headless") for dep in run_deps)
        assert any(dep.startswith("pyside6 >=6.5") for dep in run_deps)

    # Stdlib structural checks (always run even without PyYAML installed).
    headless_match = re.search(
        r"  - name: fijera-headless\n(.*?)(?=  - name: )", text, re.S
    )
    assert headless_match is not None, "missing fijera-headless output block"
    headless_blk = headless_match.group(1)
    assert "noarch: python" in headless_blk
    assert "pyside6 >=" not in headless_blk.lower()
    assert "- fijera.api" in headless_blk
    assert "--info --json" in headless_blk
    assert "PySide6" in headless_blk and "is None" in headless_blk

    meta_match = re.search(r"  - name: \{\{ name\|lower \}\}\n(.*?)(?=about:)", text, re.S)
    assert meta_match is not None, "missing fijera metapackage output block"
    meta_blk = meta_match.group(1)
    assert "{{ pin_subpackage('fijera-headless', exact=True) }}" in meta_blk
    assert "- pyside6 >=6.5" in meta_blk


def test_containers_workflow_yaml_permissions_gate_and_pinned_shas() -> None:
    text = _read_lf_text(".github/workflows/containers.yml")
    assert "\t" not in text, "containers.yml must not contain tab indentation"

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None

    if yaml is not None:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict)
        assert parsed["permissions"] == {"contents": "read"}
        assert "build-headless" in parsed["jobs"]
        assert "publish-headless" in parsed["jobs"]

    top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
    assert top_perms is not None
    assert "contents: read" in top_perms.group(1)
    assert "write" not in top_perms.group(1)

    assert "workflow_dispatch:" in text
    assert "vars.ENABLE_CONTAINER_PUBLISH == 'true'" in text
    assert "persist-credentials: false" in text
    assert "packaging/docker/Dockerfile" in text
    assert "--target headless" in text
    assert "--info --json" in text

    uses_lines = re.findall(r"uses:\s*(\S+)", text)
    assert uses_lines, "expected pinned GitHub Actions uses: entries"
    for ref in uses_lines:
        assert re.match(r"^[^@]+@[0-9a-f]{40}$", ref), f"action not pinned to full SHA: {ref!r}"


def test_hpc_recipes_and_docs_structure() -> None:
    cfg_text = _read_lf_text("examples/hpc/config.yaml")
    assert "\t" not in cfg_text
    for key in ("input_dir:", "output_dir:", "pattern:", "workers:", "container:", "samples:"):
        assert key in cfg_text

    snake_text = _read_lf_text("examples/hpc/Snakefile")
    for token in (
        'configfile: "config.yaml"',
        "container:",
        "rule all:",
        "rule inspect_sample:",
        "rule batch_folder:",
        "--batch-folder",
        "--workers {threads}",
        "--results-csv",
        "--qc-report",
    ):
        assert token in snake_text, f"Snakefile missing {token!r}"

    nf_text = _read_lf_text("examples/hpc/main.nf")
    for token in (
        "nextflow.enable.dsl = 2",
        "process FIJERA_INSPECT",
        "process FIJERA_BATCH_FOLDER",
        "workflow {",
        "--batch-folder",
        "--workers ${task.cpus}",
    ):
        assert token in nf_text, f"main.nf missing {token!r}"

    nf_cfg_text = _read_lf_text("examples/hpc/nextflow.config")
    for token in (
        "profiles {",
        "docker.enabled",
        "apptainer.enabled",
        "process.executor       = 'slurm'",
    ):
        assert token in nf_cfg_text, f"nextflow.config missing {token!r}"

    sbatch_text = _read_lf_text("examples/hpc/submit_fijera.sbatch")
    assert sbatch_text.startswith("#!/usr/bin/env bash\n")
    for token in (
        "#SBATCH --job-name=fijera-batch",
        "set -euo pipefail",
        "--batch-folder",
        '--workers "${SLURM_CPUS_PER_TASK:-4}"',
        "apptainer exec",
    ):
        assert token in sbatch_text, f"submit_fijera.sbatch missing {token!r}"

    docs_text = _read_lf_text("docs/hpc-containers.md")
    for token in (
        "packaging/docker/Dockerfile",
        "gui-offscreen",
        "packaging/apptainer/fijera.def",
        "fijera-headless",
        ".github/workflows/containers.yml",
        "examples/hpc/Snakefile",
        "examples/hpc/main.nf",
        "examples/hpc/submit_fijera.sbatch",
    ):
        assert token in docs_text, f"docs/hpc-containers.md missing {token!r}"


def test_submit_fijera_sbatch_bash_syntax_when_bash_present() -> None:
    git_bash = pathlib.Path(r"C:\Program Files\Git\bin\bash.exe")
    bash_exe = str(git_bash) if git_bash.is_file() else shutil.which("bash")
    if bash_exe is None:
        pytest.skip("bash not installed")
    sbatch = REPO_ROOT / "examples" / "hpc" / "submit_fijera.sbatch"
    proc = subprocess.run(
        [bash_exe, "-n", str(sbatch)],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, f"bash -n failed: {proc.stderr}"


def test_local_headless_cli_info_and_batch_folder_dry_run(tmp_path: pathlib.Path) -> None:
    env = _subprocess_env()

    info_proc = subprocess.run(
        [sys.executable, "-m", "fijera", "--no-prefs", "--info", "--json"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert info_proc.returncode == 0, info_proc.stderr
    info_data = json.loads(info_proc.stdout)
    assert "fijera_version" in info_data

    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "out"
    raw_dir.mkdir()
    tifffile.imwrite(raw_dir / "fov_01.ome.tif", np.zeros((16, 16), dtype=np.uint16))

    batch_proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "fijera",
            "--no-prefs",
            "--batch-folder",
            str(raw_dir),
            "--out-dir",
            str(out_dir),
            "--output-format",
            "ome-tiff",
            "--dry-run",
            "--json",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert batch_proc.returncode == 0, batch_proc.stderr
    summary = json.loads(batch_proc.stdout)
    assert summary["dry_run"] is True
    assert summary["total"] == 1


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker CLI not installed")
def test_docker_headless_build_runtime_optional() -> None:
    proc = subprocess.run(
        [
            "docker",
            "build",
            "-f",
            "packaging/docker/Dockerfile",
            "--target",
            "headless",
            "--check",
            ".",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.skipif(shutil.which("snakemake") is None, reason="snakemake not installed")
def test_snakemake_dry_run_optional() -> None:
    proc = subprocess.run(
        [
            "snakemake",
            "--snakefile",
            "examples/hpc/Snakefile",
            "--configfile",
            "examples/hpc/config.yaml",
            "--dry-run",
            "--cores",
            "1",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr


@pytest.mark.skipif(shutil.which("nextflow") is None, reason="nextflow not installed")
def test_nextflow_config_check_optional() -> None:
    proc = subprocess.run(
        ["nextflow", "config", "-profile", "apptainer", "examples/hpc/main.nf"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
