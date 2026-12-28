"""Release documentation consistency checks for Fijera v0.2.0 through v0.7.0."""
from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_changelog_has_v050_v040_v030_v021_v020_and_v010_sections():
    """CHANGELOG.md follows Keep a Changelog format with [0.5.0] through [0.1.0] entries."""
    changelog_path = ROOT / "CHANGELOG.md"
    assert changelog_path.is_file()
    raw = changelog_path.read_bytes()
    assert b"\r\n" not in raw, "CHANGELOG.md must use LF line endings"
    text = raw.decode("utf-8")

    assert "## [0.7.0] - 2026-12-27" in text
    assert "## [0.6.0] - 2026-12-18" in text
    assert text.index("## [0.7.0]") < text.index("## [0.6.0]") < text.index("## [0.5.0]")
    assert "## [0.5.0] - 2026-12-07" in text
    assert "## [0.4.0] - 2026-11-27" in text
    assert "## [0.3.0] - 2026-11-25" in text
    assert "## [0.2.1] - 2026-11-24" in text
    assert "## [0.2.0] - 2026-11-23" in text
    assert "## [0.1.0] - 2026-11-22" in text
    assert (
        text.index("## [0.5.0]")
        < text.index("## [0.4.0]")
        < text.index("## [0.3.0]")
        < text.index("## [0.2.1]")
        < text.index("## [0.2.0]")
        < text.index("## [0.1.0]")
    )

    for expected in (
        "Fijera",
        "pip install fijera",
        "fijera.plugins",
        "423",
        "240/240",
        "examples/plugins/bioimaging_suite/",
        "test_layer_b_validation.py",
        "labels_to_rois",
        "packaging/conda-recipe/meta.yaml",
        "420",
        "70/70",
        "Overlay.is_selectable",
        "ThreadLister",
        "--tier1",
        "Channels Tool",
        "Stack.setDimensions",
        "Dialog.",
        "File.open",
        "Table.applyMacro",
        "Executer",
        "save_ome_zarr",
        "to_napari_layer",
        "to_xarray",
        "--batch-folder",
        "50/50",
        "docs/releases/v0.3.0.md",
        "ADR 0023",
        "pyfiji.api",
        "entry_points",
        "examples/plugins/seg_demo",
        "examples/plugins/batch_quant",
        "AutoThresholder",
        "Auto Threshold",
        "248/249",
        "pyfiji.ext.readers",
        "pyfiji.ext.virtual_stack",
        "OFL-1.1.txt",
        "pyfiji --version",
        "packaging/release_check.py",
        "benchmarks/macro_corpus.py",
        "247/249",
    ):
        assert expected in text, f"CHANGELOG.md missing {expected!r}"


def test_release_notes_and_imagesc_announcement_draft():
    """docs/releases/v0.2.0.md through v0.7.0.md have release notes, Image.sc draft, and notices."""
    for version in ("v0.2.0", "v0.3.0", "v0.4.0", "v0.5.0", "v0.6.0", "v0.7.0"):
        notes_path = ROOT / "docs" / "releases" / f"{version}.md"
        assert notes_path.is_file(), f"missing {notes_path}"
        raw = notes_path.read_bytes()
        assert b"\r\n" not in raw, f"{notes_path.name} must use LF line endings"
        text = raw.decode("utf-8")
        lower = text.lower()

        assert f"GitHub Release Notes (`{version}`)" in text
        assert "Image.sc Community Announcement Draft" in text
        if version in ("v0.5.0", "v0.6.0", "v0.7.0"):
            assert "Fijera" in text
            assert "pip install fijera" in text
            assert 'pip install "fijera[codecs,formats]"' in text
        else:
            assert "pip install pyfiji" in text
            assert 'pip install "pyfiji[codecs,formats]"' in text
        assert "api.open_image" in text
        assert "virtual=True" in text

        # Honest scope & non-affiliation notice
        assert "not affiliated" in lower
        assert "imagej" in lower and "fiji" in lower
        assert "cleanroom" in lower
        assert "gpl" in lower
        assert "NotTranscribed" in text
        assert "compression code 7" in lower or "compression 7" in lower

        # Required community links
        for target in (
            "benchmarks/README.md",
            "examples/plugins/",
            "CONTRIBUTING.md",
            "CHANGELOG.md",
        ):
            assert target in text, f"{notes_path.name} missing link to {target!r}"

        # Every relative local markdown link resolves on disk
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (notes_path.parent / target).resolve()
            assert resolved.exists(), f"{notes_path.name} broken link: {target!r} -> {resolved}"

    v030_text = (ROOT / "docs" / "releases" / "v0.3.0.md").read_text(encoding="utf-8")
    for expected in (
        "docs/python-api.md",
        "save_ome_zarr",
        "--batch-folder",
        "to_napari_layer",
        "to_xarray",
        "50/50",
    ):
        assert expected in v030_text, f"docs/releases/v0.3.0.md missing {expected!r}"

    v040_text = (ROOT / "docs" / "releases" / "v0.4.0.md").read_text(encoding="utf-8")
    for expected in (
        "docs/python-api.md",
        "docs/validation.md",
        "ThreadLister",
        "Overlay Options",
        "Overlay.is_selectable",
        "AVI_Writer",
        "batch_process",
        "sample_image",
        "export_report",
        "api_bench.py",
        "80/80",
    ):
        assert expected in v040_text, f"docs/releases/v0.4.0.md missing {expected!r}"
    for overclaim in ("pixel for pixel", "Fiji replacement"):
        assert overclaim.lower() not in v040_text.lower(), (
            f"docs/releases/v0.4.0.md must avoid overclaim {overclaim!r}"
        )

    v050_text = (ROOT / "docs" / "releases" / "v0.5.0.md").read_text(encoding="utf-8")
    for expected in (
        "docs/python-api.md",
        "docs/validation.md",
        "Fijera",
        "fijera-0.5.0-py3-none-any.whl",
        "423",
        "240/240",
        "examples/plugins/bioimaging_suite/",
        "test_layer_b_validation.py",
        "api.labels_to_rois",
        "--pipeline",
        "--inspect",
        "--qc-report",
        "packaging/conda-recipe/meta.yaml",
    ):
        assert expected in v050_text, f"docs/releases/v0.5.0.md missing {expected!r}"
    for overclaim in ("pixel for pixel", "Fiji replacement"):
        assert overclaim.lower() not in v050_text.lower(), (
            f"docs/releases/v0.5.0.md must avoid overclaim {overclaim!r}"
        )

    v060_text = (ROOT / "docs" / "releases" / "v0.6.0.md").read_text(encoding="utf-8")
    for expected in (
        "docs/python-api.md",
        "docs/validation.md",
        "docs/unbuilt-inventory.md",
        "Fijera",
        "fijera-0.6.0-py3-none-any.whl",
        "423",
        "240/240",
        "153/240",
        "148/148",
        "ce9bf067",
        "packaging/conda-recipe/meta.yaml",
    ):
        assert expected in v060_text, f"docs/releases/v0.6.0.md missing {expected!r}"
    for overclaim in ("pixel for pixel", "Fiji replacement"):
        assert overclaim.lower() not in v060_text.lower(), (
            f"docs/releases/v0.6.0.md must avoid overclaim {overclaim!r}"
        )

    v070_text = (ROOT / "docs" / "releases" / "v0.7.0.md").read_text(encoding="utf-8")
    for expected in (
        "docs/python-api.md",
        "docs/api-reference.md",
        "docs/validation.md",
        "docs/unbuilt-inventory.md",
        "docs/hpc-containers.md",
        "Fijera",
        "fijera-0.7.0-py3-none-any.whl",
        "MITNC-1.0",
        "169",
        "216",
        "231",
        "233",
        "241",
        "400",
        "428",
        "432",
        "436",
        "440",
        "444",
        "423",
        "240/240",
        "154/240",
        "148/148",
        "62",
        "39-module",
        "40-module",
        "42-module",
        "51",
        "17",
        "393",
        "395",
        "397",
        "9,225",
        "9,384",
        "9,776",
        "9,859",
        "9,886",
        "1217",
        "1218",
        "1752",
        "1753",
        "packaging/conda-recipe/meta.yaml",
    ):
        assert expected in v070_text, f"docs/releases/v0.7.0.md missing {expected!r}"
    for overclaim in ("pixel for pixel", "Fiji replacement"):
        assert overclaim.lower() not in v070_text.lower(), (
            f"docs/releases/v0.7.0.md must avoid overclaim {overclaim!r}"
        )


def test_scripting_guide_documents_all_three_surfaces():
    """docs/scripting.md exists, uses LF endings, and covers macros, `ij.*`, and `fijera.api`."""
    guide_path = ROOT / "docs" / "scripting.md"
    assert guide_path.is_file(), "missing docs/scripting.md"
    raw = guide_path.read_bytes()
    assert b"\r\n" not in raw, "docs/scripting.md must use LF line endings"
    text = raw.decode("utf-8")

    for expected in (
        "fijera",
        "from fijera import api",
        "ImageStack",
        "ij.process",
        "ij.gui",
        "ij.io",
        "ij.measure",
        "ij.plugin",
        "ij.plugin.filter",
        "ij.plugin.frame",
        "from ij import",
        "--batch-folder",
        "--macro",
        "240/240",
        "50/50",
        "NotTranscribed",
        "to_numpy",
        "toNumpy",
    ):
        assert expected in text, f"docs/scripting.md missing {expected!r}"

    # Cross-linked from the API reference, and every relative link resolves on disk
    api_text = (ROOT / "docs" / "python-api.md").read_text(encoding="utf-8")
    assert "scripting.md" in api_text, "docs/python-api.md must link to docs/scripting.md"
    for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
        target = match.group(1).split("#", 1)[0].strip()
        if not target or "://" in target or target.startswith("mailto:"):
            continue
        resolved = (guide_path.parent / target).resolve()
        assert resolved.exists(), f"docs/scripting.md broken link: {target!r} -> {resolved}"


def test_readme_links_and_release_highlights():
    """README.md links to CHANGELOG, CONTRIBUTING, examples/plugins, benchmarks, and release notes."""
    readme_path = ROOT / "README.md"
    raw = readme_path.read_bytes()
    assert b"\r\n" not in raw, "README.md must use LF line endings"
    readme = raw.decode("utf-8")

    for target in (
        "CHANGELOG.md",
        "docs/releases/v0.7.0.md",
        "docs/releases/v0.6.0.md",
        "docs/releases/v0.5.0.md",
        "docs/releases/v0.4.0.md",
        "docs/releases/v0.3.0.md",
        "docs/releases/v0.2.0.md",
        "docs/hpc-containers.md",
        "CONTRIBUTING.md",
        "examples/plugins/",
        "examples/plugins/bioimaging_suite/README.md",
        "examples/plugins/seg_demo/README.md",
        "examples/plugins/batch_quant/README.md",
        "benchmarks/README.md",
    ):
        assert target in readme, f"README.md missing reference to {target!r}"

    assert "Fijera" in readme
    assert "42-module" in readme
    assert "241" in readme
    assert "444" in readme
    assert "pip install fijera" in readme
    assert "--version" in readme
    assert "--batch-folder" in readme
    assert "--pipeline" in readme
    assert "--inspect" in readme
    assert "--qc-report" in readme
    assert "--dry-run" in readme
    assert "--resume" in readme
    assert "save_ome_zarr" in readme
    assert "to_napari_layer" in readme
    assert "to_xarray" in readme
    assert "240-macro" in readme
    assert "240/240 passing" in readme
    assert "virtual=True" in readme
    assert "248/249" in readme
    assert "247/249" not in readme

    # Existing docs/example targets on disk resolve cleanly
    for rel in (
        "CHANGELOG.md",
        "docs/releases/v0.7.0.md",
        "docs/releases/v0.6.0.md",
        "docs/releases/v0.5.0.md",
        "docs/releases/v0.4.0.md",
        "docs/releases/v0.3.0.md",
        "docs/releases/v0.2.0.md",
        "docs/hpc-containers.md",
        "CONTRIBUTING.md",
        "examples/plugins/bioimaging_suite/README.md",
        "examples/plugins/seg_demo/README.md",
        "examples/plugins/batch_quant/README.md",
        "licenses/OFL-1.1.txt",
    ):
        assert (ROOT / rel).is_file(), f"linked file missing: {rel}"


def test_post_tiers13_docs_and_mkdocs_sync() -> None:
    """mkdocs.yml, docs/index.md, docs/unbuilt-inventory.md, and handover.md match v0.7.0-rc counts."""
    mkdocs_text = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "42-module cleanroom bioimaging API" in mkdocs_text
    assert "v0.7.0: releases/v0.7.0.md" in mkdocs_text

    index_text = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    for expected in ("42-module", "241", "444", "51", "hpc-containers.md", "releases/v0.7.0.md"):
        assert expected in index_text, f"docs/index.md missing {expected!r}"
    assert "33-module" not in index_text
    assert "169 public API" not in index_text

    inv_text = (ROOT / "docs" / "unbuilt-inventory.md").read_text(encoding="utf-8")
    for expected in (
        "393",
        "395",
        "397",
        "9,225",
        "9,384",
        "9,776",
        "9,859",
        "9,886",
        "1217",
        "1218",
        "1749",
        "1752",
        "1753",
    ):
        assert expected in inv_text, f"docs/unbuilt-inventory.md missing {expected!r}"

    handover_text = (ROOT / "docs" / "agents" / "handover.md").read_text(encoding="utf-8")
    for expected in ("241", "440", "444", "51", "397", "9,886", "9,859", "9,776", "1218/1753/10"):
        assert expected in handover_text, f"docs/agents/handover.md missing {expected!r}"


def test_changelog_v060_precedes_v050_with_wave_markers():
    """`## [0.6.0]` sits above `## [0.5.0]`, below `## [Unreleased]`, and names the Wave 13-101 milestones."""
    raw = (ROOT / "CHANGELOG.md").read_bytes()
    assert b"\r\n" not in raw, "CHANGELOG.md must use LF line endings"
    text = raw.decode("utf-8")
    assert text.count("## [Unreleased]") == 1
    assert text.index("## [Unreleased]") < text.index("## [0.7.0] - 2026-12-27")
    assert text.index("## [0.7.0] - 2026-12-27") < text.index("## [0.6.0] - 2026-12-18")
    start = text.index("## [0.6.0] - 2026-12-18")
    end = text.index("## [0.5.0] - 2026-12-07")
    assert start < end
    section = text[start:end]
    for marker in (
        "140",
        "149",
        "21",
        "21 -> 13",
        "validate_scoreboard.py",
        "ZIP64",
        "266",
        "282",
        "153/240",
        "226 -> 3",
        "293",
        "3 -> 2",
        "306",
        "319",
        "324",
        "2,637 s",
        "_flush_leaked_qt_widgets",
        "--workers",
        "sampled_cells",
        "1,286 s",
        "13 -> 8",
        "52",
        "menu_census",
        "redaction_sweep",
        "affine_fit_survey",
        "1,242 s",
        "8 -> 7",
        "53",
        "334",
        "zproject_survey",
        "convolve_lines",
        "1,244 s",
        "7 -> 6",
        "`54` swept tools",
        "339",
        "session_witness",
        "parse_properties",
        "941 s",
        "381",
        "376 -> 381",
        "148/148",
        "ce9bf067",
        "np.errstate",
    ):
        assert marker in section, f"[0.6.0] missing {marker!r}"


def test_handover_and_scripting_reflect_wave_45():
    """handover.md carries Wave 45 counts, keeps section 2 rules, and both files link cleanly."""
    for rel in ("docs/agents/handover.md", "docs/scripting.md"):
        path = ROOT / rel
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{rel} must use LF line endings"
        text = raw.decode("utf-8")
        assert "13 of them" not in text and "90 `NotTranscribed`" not in text
        for match in re.finditer(r"\[[^\]]+\]\(([^)]+)\)", text):
            target = match.group(1).split("#", 1)[0].strip()
            if not target or "://" in target or target.startswith("mailto:"):
                continue
            resolved = (path.parent / target).resolve()
            assert resolved.exists(), f"{rel} broken link: {target!r} -> {resolved}"

    scripting = (ROOT / "docs" / "scripting.md").read_text(encoding="utf-8")
    assert "14 of them" in scripting

    handover = (ROOT / "docs" / "agents" / "handover.md").read_text(encoding="utf-8")
    for expected in (
        "## 2. Hard rules",
        "Never launch Fiji or ImageJ with a window",
        "`C:\\Utility\\Fiji.app`",
        "~/.imagej/IJ_Prefs.txt",
        "`hel1.tif`",
        "`smFRETAnalyzer-1.0.0-SNAPSHOT.jar`",
        "`AGENTS.md`",
        "--no-verify",
        "`81`",
        "`149/149`",
        "`282`",
        "`153/240`",
        "226 -> 3",
        "21 -> 13",
        "0d7ef38d",
        "validate_scoreboard.py",
        "BATCH_GATE_PYTEST_CAP",
        "`293`",
        "3 -> 2",
        "2,767 s",
        "`306`",
        "`319`",
        "`324`",
        "2,637 s",
        "_flush_leaked_qt_widgets",
        "--workers",
        "sampled_cells",
        "1,286 s",
        "13 -> 8",
        "52",
        "menu_census",
        "redaction_sweep",
        "affine_fit_survey",
        "`334`",
        "1,242 s",
        "8 -> 7",
        "53",
        "zproject_survey",
        "convolve_lines",
        "`339`",
        "1,244 s",
        "7 -> 6",
        "`54` swept tools",
        "session_witness",
        "parse_properties",
        "`148/148`",
        "`381`",
        "ce9bf067",
        "941 s",
        "`75`",
        "19,307/19,307",
    ):
        assert expected in handover, f"handover.md missing {expected!r}"
    assert "so `ruff check` can become blocking" not in handover, (
        "handover.md still lists the Ruff backlog, but ruff check is already blocking in ci.yml"
    )
