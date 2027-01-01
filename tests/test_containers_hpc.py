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

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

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


def _render_conda_meta_for_yaml(text: str, version: str) -> str:
    """Substitute Jinja2 expressions in meta.yaml so YAML structure can be parsed."""
    rendered = re.sub(r"\{%-?\s*set\s+.*?%\}\n?", "", text)
    replacements = {
        "{{ name|lower }}": "fijera",
        "{{ name }}": "fijera",
        "{{ name[0] }}": "f",
        "{{ version }}": version,
        "{{ PYTHON }}": "python",
        "{{ pin_subpackage('fijera-headless', exact=True) }}": f"fijera-headless =={version}",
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


def test_conda_meta_yaml_split_outputs_and_version_sync() -> None:
    expected_version = tomllib.loads(_read_lf_text("pyproject.toml"))["project"]["version"]
    text = _read_lf_text("packaging/conda-recipe/meta.yaml")
    assert '{% set name = "fijera" %}' in text
    assert f'{{% set version = "{expected_version}" %}}' in text
    assert "\t" not in text, "meta.yaml must not contain tab indentation"

    rendered = _render_conda_meta_for_yaml(text, expected_version)
    assert "{{" not in rendered and "{%" not in rendered, f"unrendered Jinja2 in: {rendered}"

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        headless_match = re.search(
            r"  - name: fijera-headless\n(.*?)(?=  - name: )", text, re.S
        )
        assert headless_match is not None, "missing fijera-headless output block"
        headless_blk = headless_match.group(1)
        assert "noarch: python" in headless_blk
        assert "pyside6 >=" not in headless_blk.lower()
    else:
        data = yaml.safe_load(rendered)
        assert isinstance(data, dict)
        assert data["package"]["name"] == "fijera"
        assert str(data["package"]["version"]) == expected_version
        outputs = {out["name"]: out for out in data["outputs"]}
        assert set(outputs.keys()) == {"fijera-headless", "fijera"}

        headless = outputs["fijera-headless"]
        assert headless["build"]["noarch"] == "python"
        assert all("pyside6" not in str(dep).lower() for dep in headless["requirements"]["run"])
        assert "fijera.api" in headless["test"]["imports"]

        meta_pkg = outputs["fijera"]
        run_deps = [str(dep) for dep in meta_pkg["requirements"]["run"]]
        assert any(dep.startswith("fijera-headless") for dep in run_deps)
        assert any("pyside6" in dep.lower() for dep in run_deps)


def test_containers_workflow_yaml_permissions_and_publish_gate() -> None:
    text = _read_lf_text(".github/workflows/containers.yml")
    assert "\t" not in text, "containers.yml must not contain tab indentation"

    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        pass
    else:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict)
        assert parsed["permissions"] == {"contents": "read"}
        assert {"build-headless", "build-gui-offscreen", "publish-headless"} <= set(parsed["jobs"])

    top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
    assert top_perms is not None
    assert "contents: read" in top_perms.group(1)
    assert "write" not in top_perms.group(1)
    assert "vars.ENABLE_CONTAINER_PUBLISH == 'true'" in text


def test_hpc_config_yaml_is_valid() -> None:
    cfg_text = _read_lf_text("examples/hpc/config.yaml")
    assert "\t" not in cfg_text
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        assert "input_dir:" in cfg_text and "output_dir:" in cfg_text
    else:
        parsed = yaml.safe_load(cfg_text)
        assert isinstance(parsed, dict)
        assert {"input_dir", "output_dir", "workers"} <= set(parsed)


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
    if proc.returncode != 0 and "unknown flag: --check" in (proc.stderr or ""):
        pytest.skip("docker CLI does not support build --check")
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
