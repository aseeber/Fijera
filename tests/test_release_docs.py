"""Release documentation consistency checks for PyFiji v0.2.0."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def test_changelog_has_v020_and_v010_sections():
    """CHANGELOG.md follows Keep a Changelog format with [0.2.0] and [0.1.0] entries."""
    changelog_path = ROOT / "CHANGELOG.md"
    assert changelog_path.is_file()
    text = changelog_path.read_text(encoding="utf-8")

    assert "## [0.2.1] - 2026-11-24" in text
    assert "## [0.2.0] - 2026-11-23" in text
    assert "## [0.1.0] - 2026-11-22" in text
    assert text.index("## [0.2.1]") < text.index("## [0.2.0]") < text.index("## [0.1.0]")

    for expected in (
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
    """docs/releases/v0.2.0.md has GitHub release notes, Image.sc draft, and notices."""
    notes_path = ROOT / "docs" / "releases" / "v0.2.0.md"
    assert notes_path.is_file()
    text = notes_path.read_text(encoding="utf-8")
    lower = text.lower()

    assert "GitHub Release Notes (`v0.2.0`)" in text
    assert "Image.sc Community Announcement Draft" in text
    assert 'pip install pyfiji' in text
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
        assert target in text, f"docs/releases/v0.2.0.md missing link to {target!r}"


def test_readme_links_and_v020_highlights():
    """README.md links to CHANGELOG, CONTRIBUTING, examples/plugins, benchmarks, and release notes."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    for target in (
        "CHANGELOG.md",
        "docs/releases/v0.2.0.md",
        "CONTRIBUTING.md",
        "examples/plugins/",
        "examples/plugins/seg_demo/README.md",
        "examples/plugins/batch_quant/README.md",
        "benchmarks/README.md",
    ):
        assert target in readme, f"README.md missing reference to {target!r}"

    assert "--version" in readme
    assert "virtual=True" in readme
    assert "248/249" in readme
    assert "247/249" not in readme

    # Existing docs/example targets on disk resolve cleanly
    for rel in (
        "CHANGELOG.md",
        "docs/releases/v0.2.0.md",
        "CONTRIBUTING.md",
        "examples/plugins/seg_demo/README.md",
        "examples/plugins/batch_quant/README.md",
        "licenses/OFL-1.1.txt",
    ):
        assert (ROOT / rel).is_file(), f"linked file missing: {rel}"
