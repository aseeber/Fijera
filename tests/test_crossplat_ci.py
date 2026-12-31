"""Cross-platform GitHub Actions CI, SIL OFL-1.1 license, and Liberation Sans fallback tests (B13-4)."""
from __future__ import annotations

import json
import pathlib
import re
import textwrap

import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
OFL_LICENSE = REPO_ROOT / "licenses" / "OFL-1.1.txt"
NOTICE_MD = REPO_ROOT / "licenses" / "NOTICE.md"

CORE_TIER1_FAST_TESTS = (
    "tests/test_plugins.py",
    "tests/test_ext_layer.py",
    "tests/test_api.py",
    "tests/test_ext_readers.py",
    "tests/test_auto_thresholder_all.py",
    "tests/test_auto_threshold_ext.py",
    "tests/test_lgpl_about_notice.py",
    "tests/test_fast_gate.py",
    "tests/test_crossplat_ci.py",
    "tests/test_macro_jit.py",
    "tests/test_scientific_workflows_e2e.py",
    "tests/test_colocalization_b38.py",
    "tests/test_ome_roundtrip_w9.py",
    "tests/test_batch_cli.py",
    "tests/test_doctor_debugger.py",
    "tests/test_doctor_diagnostics_edges.py",
)


_YAML_KEY = r"(?:[A-Za-z_][A-Za-z0-9_.-]*|\"[^\"]*\"|'[^']*')"
_YAML_TOP_KEY_RE = re.compile(rf"^{_YAML_KEY}:(?:\s|$)")
_YAML_MAP_KEY_RE = re.compile(rf"^\s*{_YAML_KEY}:(?:\s|$)")
_YAML_BLOCK_HEADER_RE = re.compile(
    rf"^(\s*)(- +)?{_YAML_KEY}:\s*[|>](?:[+-]\d*|\d+[+-]?)?\s*(?:#.*)?$"
)


def _validate_yaml_stdlib(text: str) -> None:
    """Deterministic zero-dependency YAML structural checks for GitHub workflow files."""
    lines = text.splitlines()
    assert lines, "workflow is empty"
    block_indent: int | None = None  # key indent of the open block scalar, if any
    for idx, line in enumerate(lines, start=1):
        assert "\t" not in line, f"tab indentation in workflow line {idx}: {line!r}"
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent == 0:
            assert _YAML_TOP_KEY_RE.match(line), (
                f"column-0 line {idx} is not a top-level mapping key: {line!r}"
            )
        if block_indent is not None:
            if indent > block_indent:
                continue  # block scalar content
            assert stripped.startswith("- ") or stripped == "-" or _YAML_MAP_KEY_RE.match(line), (
                f"line {idx} dedents out of a block scalar without being a key or item: {line!r}"
            )
            block_indent = None
        else:
            assert indent % 2 == 0 or indent > 6, (
                f"unexpected odd top-level indentation ({indent}) at line {idx}: {line!r}"
            )
        header = _YAML_BLOCK_HEADER_RE.match(line)
        if header:
            block_indent = len(header.group(1)) + len(header.group(2) or "")

    top_keys = {
        line.split(":", 1)[0].strip()
        for line in lines
        if line and not line.startswith(" ") and not line.startswith("#") and ":" in line
    }
    assert {"name", "on", "jobs"}.issubset(top_keys), f"missing top-level YAML keys: {top_keys}"


def _validate_yaml_structure(
    text: str, *, required_jobs: tuple[str, ...] = ("test", "packaging")
) -> None:
    """Validate YAML structure with PyYAML if installed, plus deterministic stdlib checks."""
    try:
        import yaml  # type: ignore[import-not-found]
    except ImportError:
        yaml = None

    if yaml is not None:
        parsed = yaml.safe_load(text)
        assert isinstance(parsed, dict)
        assert "jobs" in parsed and isinstance(parsed["jobs"], dict)
        for job in required_jobs:
            assert job in parsed["jobs"], f"missing job {job!r}"

    _validate_yaml_stdlib(text)


def test_all_workflows_parse_cleanly() -> None:
    """Every `.github/workflows/*.yml` passes the structural validator (ci.yml needs its jobs)."""
    files = sorted(CI_WORKFLOW.parent.glob("*.yml"))
    names = {p.name for p in files}
    assert {"ci.yml", "ij-conformance.yml", "release.yml"} <= names
    for path in files:
        required = ("test", "packaging") if path.name == "ci.yml" else ()
        _validate_yaml_structure(path.read_text(encoding="utf-8"), required_jobs=required)


def test_all_external_actions_are_pinned_to_full_commit_shas() -> None:
    for workflow in sorted(CI_WORKFLOW.parent.glob("*.yml")):
        for lineno, line in enumerate(workflow.read_text(encoding="utf-8").splitlines(), 1):
            match = re.match(r"""^\s*(?:-\s+)?["']?uses["']?\s*:\s*(.*)$""", line)
            if not match:
                continue
            action = match[1].split("#", 1)[0].strip().strip("\"'")
            if action.startswith("./"):
                continue
            assert re.fullmatch(r"[^@\s]+@[0-9a-fA-F]{40}", action), (
                f"{workflow.name}:{lineno} must pin the action to a full commit SHA: {line}"
            )


def test_portable_exact_match_gate_also_runs_on_manual_full_sweeps(tmp_path, monkeypatch):
    text = CI_WORKFLOW.with_name("ij-conformance.yml").read_text(encoding="utf-8")
    step = text.split("      - name: Run and assert the portable extended subset\n")[1]
    step = step.split("\n      - name:")[0]
    assert not re.search(r"^        (if|continue-on-error):", step, re.M)
    assert '--only "$PORTABLE_IDS"' in step
    assert "inputs.full_sweep" in step
    source = step.split("python - <<'PY'\n")[1].split("\n          PY")[0]
    validator = compile(textwrap.dedent(source), "ij-conformance.yml", "exec")
    manifest = REPO_ROOT / "benchmarks" / "ij_portable.json"
    data = json.loads(manifest.read_text(encoding="utf-8"))
    extended = data["extended_initial"] + data["stage_a"]
    portable = data["core"] + extended
    assert len(set(portable)) == data["expected_counts"]["active_total"] == 148

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FULL_SWEEP", "true")
    monkeypatch.setenv("PORTABLE_MANIFEST", str(manifest))
    monkeypatch.setenv("PORTABLE_REPORT", "rows.json")
    monkeypatch.setenv("PORTABLE_CONTRACT", "contract.json")
    rows = [{"id": name, "classification": "MATCH_EXACT"} for name in extended]
    contract = {
        "schema_version": "1.0", "harness_version": "test", "fijera_version": "test",
        "template_hash": "sha256:test", "evidence_tier": "imagej-verified",
        "release_date": "2026-01-01",
        "results": [{"template_id": name, "seed": 0, "outcome": "pass", "metrics": {},
                     "classification": "MATCH_EXACT"} for name in portable],
    }
    sweep_path = tmp_path / "ij-conformance-report.json"
    sweep_path.write_text(json.dumps(contract), encoding="utf-8")
    (tmp_path / "contract.json").write_text(json.dumps({
        **contract, "results": contract["results"][len(data["core"]):],
    }), encoding="utf-8")
    report = tmp_path / "rows.json"
    report.write_text(json.dumps({"n": len(rows), "rows": rows}), encoding="utf-8")
    exec(validator, {})

    rows[0]["classification"] = "MATCH_CLOSE"
    report.write_text(json.dumps({"n": len(rows), "rows": rows}), encoding="utf-8")
    with pytest.raises(SystemExit, match="MATCH_EXACT"):
        exec(validator, {})
    rows[0]["classification"] = "MATCH_EXACT"
    report.write_text(json.dumps({"n": len(rows), "rows": rows}), encoding="utf-8")
    for index in (0, -1):
        contract["results"][index]["classification"] = "MATCH_CLOSE"
        sweep_path.write_text(json.dumps(contract), encoding="utf-8")
        with pytest.raises(SystemExit, match="MATCH_EXACT"):
            exec(validator, {})
        contract["results"][index]["classification"] = "MATCH_EXACT"


def test_release_builds_native_packages_and_checks_the_archived_source_offer() -> None:
    text = CI_WORKFLOW.with_name("release.yml").read_text(encoding="utf-8")
    for job in ("build-accel-sdist", "build-accel-wheels", "publish-pypi-accel"):
        assert f"\n  {job}:\n" in text
    assert "uses: pypa/cibuildwheel@" in text
    onefolder = text.split("\n  build-onefolder:\n")[1].split("\n  github-release:\n")[0]
    assert "--artifacts-only --dist dist" in onefolder
    assert "LGPL-SOURCE-MANIFEST.txt" in onefolder


def test_yaml_validator_rejects_block_scalar_dedent_regressions() -> None:
    """Reproduces the ci.yml:653 regression (column-0 and shallow non-key dedent in `run: |`)."""
    bad_col0 = (
        "name: x\n"
        "on: push\n"
        "jobs:\n"
        "  test:\n"
        "    steps:\n"
        "      - run: |\n"
        "          printf 'a\n"
        'run("b");\n'
        "' > snippet.ijm\n"
    )
    with pytest.raises(AssertionError, match="column-0"):
        _validate_yaml_stdlib(bad_col0)

    bad_dedent = (
        "name: x\n"
        "on: push\n"
        "jobs:\n"
        "  test:\n"
        "    steps:\n"
        "      - run: |\n"
        "          printf 'a\n"
        "        bare_continuation_line\n"
    )
    with pytest.raises(AssertionError, match="dedents out of a block scalar"):
        _validate_yaml_stdlib(bad_dedent)

    good = bad_col0.split("          printf")[0] + "          printf 'a' > snippet.ijm\n"
    _validate_yaml_structure(good, required_jobs=())


def test_ci_workflow_exists_uses_lf_and_parses_cleanly() -> None:
    """`.github/workflows/ci.yml` exists, uses LF endings, and covers the cross-platform matrix."""
    assert CI_WORKFLOW.is_file(), f"missing {CI_WORKFLOW}"
    raw = CI_WORKFLOW.read_bytes()
    assert b"\r\n" not in raw, ".github/workflows/ci.yml must use LF line endings"
    text = raw.decode("utf-8")

    _validate_yaml_structure(
        text, required_jobs=("lint", "test", "formats-zarr", "packaging", "native-accel")
    )
    accel_job = text[text.index("\n  native-accel:\n") :]
    for os_label in ("ubuntu-latest", "macos-latest", "windows-latest"):
        assert os_label in accel_job, f"native-accel job missing OS {os_label}"
    assert "tests/test_fijera_accel.py" in accel_job
    assert "API_VERSION >= 2" in accel_job

    for os_label in ("ubuntu-latest", "macos-latest", "windows-latest"):
        assert os_label in text, f"ci.yml missing matrix OS {os_label}"
    for py_ver in ("3.10", "3.12"):
        assert re.search(rf'["\']?{re.escape(py_ver)}["\']?', text), (
            f"ci.yml missing Python version {py_ver}"
        )
    assert "workflows/run.py" in text
    assert "workflows/validate_scoreboard.py" in text
    assert '-m "not slow"' in text
    for node in (
        "test_macro_language.py::test_every_cell_of_the_reference_is_this_ports_answer_too",
        "test_background_subtracter.py::test_every_cell_of_the_reference_agrees",
        "test_slicer.py::test_every_recorded_cell_of_one_drive_agrees",
    ):
        assert f"tests/{node}" in text
    for test_path in CORE_TIER1_FAST_TESTS:
        assert test_path in text, f"ci.yml missing Tier-1 fast test {test_path}"
    assert "packaging/build_onefolder.py --check" in text
    assert "verify_wheel" in text


def test_tier1_option_runs_exactly_ci_fast_tier(pytestconfig) -> None:
    """`pytest --tier1` (tests/conftest.py) keeps CI's Tier-1 files and skips every other test file."""
    conftest_path = (REPO_ROOT / "tests" / "conftest.py").resolve()
    conftest = next(
        plugin for plugin in pytestconfig.pluginmanager.get_plugins()
        if getattr(plugin, "__file__", None) and pathlib.Path(plugin.__file__).resolve() == conftest_path
    )
    files = conftest.tier1_files()
    ci_text = CI_WORKFLOW.read_text(encoding="utf-8")
    assert {path.removeprefix("tests/") for path in CORE_TIER1_FAST_TESTS} <= files
    tier1_block = re.search(
        r'-m "not slow"\s*\\\n((?:\s+tests/test_\S+(?:\s*\\)?\n)+)', ci_text
    )
    assert tier1_block is not None, "could not locate Tier-1 pytest file list in ci.yml"
    listed_paths = re.findall(r"tests/test_\S+", tier1_block.group(1))
    assert len(listed_paths) == len(set(listed_paths)), (
        "ci.yml Tier-1 pytest file list contains duplicate entries"
    )
    for name in files:
        assert (REPO_ROOT / "tests" / name).is_file(), f"ci.yml lists a missing test file: {name}"
        assert f"tests/{name}" in ci_text

    class _Config:
        def __init__(self, tier1: bool) -> None:
            self.tier1 = tier1

        def getoption(self, name, default=None):
            assert name == "--tier1"
            return self.tier1

    listed = REPO_ROOT / "tests" / "test_api.py"
    unlisted = next(p for p in sorted((REPO_ROOT / "tests").glob("test_*.py")) if p.name not in files)
    assert conftest.pytest_ignore_collect(listed, _Config(True)) is None
    assert conftest.pytest_ignore_collect(unlisted, _Config(True)) is True
    assert conftest.pytest_ignore_collect(unlisted, _Config(False)) is None
    assert conftest.pytest_ignore_collect(REPO_ROOT / "tests" / "conftest.py", _Config(True)) is None


def test_ofl_1_1_license_file_and_notice_md_reference() -> None:
    """`licenses/OFL-1.1.txt` ships with the verbatim SIL OFL 1.1 text and is linked from `licenses/NOTICE.md`."""
    assert OFL_LICENSE.is_file(), f"missing {OFL_LICENSE}"
    raw_ofl = OFL_LICENSE.read_bytes()
    assert b"\r\n" not in raw_ofl, "licenses/OFL-1.1.txt must use LF line endings"
    ofl_text = raw_ofl.decode("utf-8")

    assert "SIL OPEN FONT LICENSE" in ofl_text
    assert "Version 1.1 - 26 February 2007" in ofl_text
    for section in (
        "PREAMBLE",
        "DEFINITIONS",
        "PERMISSION & CONDITIONS",
        "TERMINATION",
        "DISCLAIMER",
        "THE FONT SOFTWARE IS PROVIDED \"AS IS\"",
    ):
        assert section in ofl_text, f"OFL-1.1.txt missing required section {section!r}"

    assert NOTICE_MD.is_file(), f"missing {NOTICE_MD}"
    raw_notice = NOTICE_MD.read_bytes()
    assert b"\r\n" not in raw_notice, "licenses/NOTICE.md must use LF line endings"
    notice_text = raw_notice.decode("utf-8")

    assert "## Liberation Sans" in notice_text
    assert "[OFL-1.1.txt](OFL-1.1.txt)" in notice_text


def test_ui_fonts_cross_platform_fallback_chain_and_resolution(tmp_path: pathlib.Path, app) -> None:
    """`pyfiji.ui.fonts` resolves Arial when present and falls back to Liberation Sans -> DejaVu Sans -> SansSerif."""
    from PySide6.QtGui import QFontInfo

    from pyfiji.ij1 import fonts as ij1_fonts
    from pyfiji.ui import fonts as ui_fonts

    assert ui_fonts.fallback_families() == (
        "Arial",
        "Liberation Sans",
        "DejaVu Sans",
        "SansSerif",
    )
    assert ui_fonts.fallback_families("Arial") == (
        "Arial",
        "Liberation Sans",
        "DejaVu Sans",
        "SansSerif",
    )
    assert ui_fonts.fallback_families("Helvetica")[0] == "Helvetica"
    assert "Liberation Sans" in ui_fonts.fallback_families("Helvetica")

    # 1. Windows / macOS where Arial is installed: resolves to Arial
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["DejaVu Sans", "Liberation Sans", "Arial"],
    ) == "Arial"

    # 2. Linux where Arial is absent and Liberation Sans is installed: resolves to Liberation Sans
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["Bitstream Vera Sans", "Liberation Sans", "DejaVu Sans"],
    ) == "Liberation Sans"

    # 3. Case-insensitive match
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["liberation sans"],
    ) == "liberation sans"

    # 4. Neither Arial nor Liberation Sans installed, but DejaVu Sans present
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["DejaVu Sans", "FreeSans"],
    ) == "DejaVu Sans"

    # 5. Last-resort fallback to SansSerif when none of the physical faces exist
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=["UnrelatedFont"],
    ) == "SansSerif"

    # 6. Bundled LiberationSans-*.ttf discovery in a future pyfiji/fonts/ directory
    fonts_dir = tmp_path / "fonts"
    fonts_dir.mkdir()
    reg_ttf = fonts_dir / "LiberationSans-Regular.ttf"
    bold_ttf = fonts_dir / "LiberationSans-Bold.ttf"
    other_file = fonts_dir / "README.txt"
    reg_ttf.write_bytes(b"placeholder-ttf-regular")
    bold_ttf.write_bytes(b"placeholder-ttf-bold")
    other_file.write_bytes(b"notes")

    discovered = ui_fonts.discover_bundled_font_files(fonts_dir)
    assert discovered == (bold_ttf, reg_ttf)
    assert ui_fonts.discover_bundled_font_files(tmp_path / "nonexistent") == ()

    # When available_families is empty but bundled LiberationSans-*.ttf exists in fonts_dir,
    # resolve_ui_family discovers Liberation Sans cleanly.
    assert ui_fonts.resolve_ui_family(
        "Arial",
        available_families=(),
        fonts_dir=fonts_dir,
    ) == "Liberation Sans"

    # 7. Default OS resolution on the live system preserves ij_font behavior on Windows/macOS
    #    and falls back cleanly to Liberation Sans / DejaVu Sans / SansSerif on Linux without Arial.
    live_resolved = ui_fonts.resolve_ui_family()
    assert live_resolved in ui_fonts.CROSSPLAT_FALLBACK_FAMILIES
    f = ui_fonts.ij_font(15)
    assert QFontInfo(f).pixelSize() == 15
    if live_resolved == "Arial":
        assert list(f.families()) == list(ij1_fonts.UI_FONT_FAMILIES)
    else:
        assert f.families()[0] == live_resolved
        assert list(f.families()) == [
            live_resolved,
            *[fam for fam in ui_fonts.fallback_families() if fam != live_resolved],
        ]


def test_formats_zarr_job_and_bare_tier1_install_purity() -> None:
    """`formats-zarr` covers zarr 2 and 3 without Qt; the ordinary test/packaging jobs never install optional readers."""
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    start = text.index("\n  formats-zarr:\n")
    end = text.index("\n  packaging:\n")
    zarr_job = text[start:end]
    assert '"zarr>=2.16,<3"' in zarr_job and '"zarr>=3,<4"' in zarr_job
    assert "apt-get" not in zarr_job and ".[dev]" not in zarr_job
    assert "tests/test_ome_zarr_writer.py" in zarr_job
    assert "tests/test_zarr_reader_integrity.py" in zarr_job
    test_job = text[text.index("\n  test:\n"):start]
    packaging_job = text[end:]
    for job in (test_job, packaging_job):
        for line in job.splitlines():
            if "pip install" in line:
                assert not re.search(r"\b(zarr|nd2|czifile|readlif)\b", line), line


def test_workflows_declare_read_only_top_level_permissions() -> None:
    """Every workflow declares top-level `permissions: contents: read` with no write grant."""
    for wf in sorted(CI_WORKFLOW.parent.glob("*.yml")):
        raw = wf.read_bytes()
        assert b"\r\n" not in raw, f"{wf.name} must use LF line endings"
        text = raw.decode("utf-8")
        top_perms = re.search(r"^permissions:\n((?:  .*\n)+)", text, re.M)
        assert top_perms is not None, f"{wf.name} missing top-level permissions block"
        assert "contents: read" in top_perms.group(1), f"{wf.name} missing contents: read"
        assert "write" not in top_perms.group(1), f"{wf.name} grants top-level write permission"
