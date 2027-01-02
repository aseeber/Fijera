"""Fast zero-Qt tests for QUAREP-LiMi Methods text, citation formatting, and CLI `--cite`."""
from __future__ import annotations

import datetime
import pathlib
import re
import sys

import numpy as np
import pytest

import pyfiji
from pyfiji import __main__ as cli
from pyfiji.ext import reproducibility
from pyfiji.ij1.image_plus import ImagePlus


def test_exports_include_new_helpers() -> None:
    assert "format_citation" in reproducibility.__all__
    assert "generate_methods_text" in reproducibility.__all__
    for name in ("export_report", "image_metadata", "session_info"):
        assert name in reproducibility.__all__


def test_format_citation_bibtex_from_repo_cff() -> None:
    parsed = reproducibility._parse_citation_cff() or {}
    author = parsed["authors"][0]
    expected_author = f"{author['family-names']}, {author['given-names']}"
    expected_year = str(parsed["date-released"])[:4]
    out = reproducibility.format_citation(style="bibtex")
    assert out.startswith("@software{")
    assert out.endswith("}")
    assert f"author = {{{expected_author}}}" in out
    assert "title = {Fijera}" in out
    assert f"version = {{{pyfiji.__version__}}}" in out
    assert f"year = {{{expected_year}}}" in out
    assert "url = {https://github.com/aseeber/Fijera}" in out
    assert "license = {LicenseRef-MITNC-1.0}" in out
    assert "{}" not in out


def test_format_citation_text_from_repo_cff() -> None:
    parsed = reproducibility._parse_citation_cff() or {}
    author = parsed["authors"][0]
    expected_author = f"{author['given-names']} {author['family-names']}"
    expected_year = str(parsed["date-released"])[:4]
    out = reproducibility.format_citation(style="text")
    assert expected_author in out
    assert f"({expected_year})" in out
    assert "Fijera" in out
    assert f"version {pyfiji.__version__}" in out
    assert "LicenseRef-MITNC-1.0 License" in out
    assert "https://github.com/aseeber/Fijera" in out
    assert "()" not in out


def test_format_citation_omits_year_when_date_released_absent(tmp_path) -> None:
    cff = tmp_path / "CITATION.cff"
    cff.write_text(
        "\n".join(
            [
                "cff-version: 1.2.0",
                'title: "Fijera Undated"',
                "authors:",
                '  - family-names: "Seeber"',
                '    given-names: "A."',
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    bib = reproducibility.format_citation(style="bibtex", cff_path=cff)
    assert "year" not in bib
    assert "{}" not in bib
    txt = reproducibility.format_citation(style="text", cff_path=cff)
    assert "()" not in txt


def test_format_citation_custom_cff_with_version_date_doi_and_authors(tmp_path) -> None:
    cff = tmp_path / "CITATION.cff"
    cff.write_text(
        "\n".join(
            [
                "cff-version: 1.2.0",
                'title: "Fijera Custom"',
                'version: "2.3.4"',
                'date-released: "2026-05-19"',
                'doi: "10.5281/zenodo.1234567"',
                'repository-code: "https://example.org/fijera"',
                "license: Apache-2.0",
                "authors:",
                '  - family-names: "Lovelace"',
                '    given-names: "Ada"',
                '  - family-names: "Turing"',
                '    given-names: "Alan"',
                '  - family-names: "Hopper"',
                '    given-names: "Grace"',
                "",
            ]
        ),
        encoding="utf-8",
    )

    bib = reproducibility.format_citation(style="bibtex", cff_path=cff)
    assert bib.startswith("@software{lovelace_fijeracustom_2026,")
    assert "author = {Lovelace, Ada and Turing, Alan and Hopper, Grace}" in bib
    assert "title = {Fijera Custom}" in bib
    assert "version = {2.3.4}" in bib
    assert "year = {2026}" in bib
    assert "doi = {10.5281/zenodo.1234567}" in bib
    assert "url = {https://example.org/fijera}" in bib
    assert "license = {Apache-2.0}" in bib

    txt = reproducibility.format_citation(style="text", cff_path=cff)
    assert "Ada Lovelace, Alan Turing, and Grace Hopper (2026)." in txt
    assert "Fijera Custom (version 2.3.4) [Software]." in txt
    assert "Apache-2.0 License." in txt
    assert "https://doi.org/10.5281/zenodo.1234567." in txt
    assert "https://example.org/fijera." in txt


def test_format_citation_missing_cff_falls_back(tmp_path, monkeypatch) -> None:
    missing = tmp_path / "does-not-exist.cff"
    bib = reproducibility.format_citation(style="bibtex", cff_path=missing)
    assert bib.startswith("@software{seeber_fijera,")
    assert f"version = {{{pyfiji.__version__}}}" in bib
    assert "author = {Seeber, A.}" in bib
    assert "year" not in bib
    assert "{}" not in bib

    monkeypatch.setattr(reproducibility, "_find_citation_cff", lambda: None)
    txt = reproducibility.format_citation(style="text")
    assert "A. Seeber." in txt
    assert f"Fijera (version {pyfiji.__version__}) [Software]." in txt
    assert "https://github.com/aseeber/Fijera." in txt


def test_format_citation_rejects_unknown_style() -> None:
    with pytest.raises(ValueError, match="Unknown citation style"):
        reproducibility.format_citation(style="apa")


def test_format_citation_escapes_bibtex_braces(tmp_path) -> None:
    cff = tmp_path / "CITATION.cff"
    cff.write_text(
        'title: "Fi{je}ra"\nauthors:\n  - name: "Core Team"\n',
        encoding="utf-8",
    )
    bib = reproducibility.format_citation(style="bibtex", cff_path=cff)
    assert r"title = {Fi\{je\}ra}" in bib
    assert "author = {Core Team}" in bib


def test_generate_methods_text_deterministic_and_complete(monkeypatch) -> None:
    fixed = datetime.datetime(2026, 6, 1, 12, 30, 0, tzinfo=datetime.timezone.utc)
    seen_metadata_only: dict[str, bool] = {}
    real_pkg_ver = reproducibility._package_version

    def _spy_pkg_ver(dist_name: str, import_name: str, *, metadata_only: bool = False):
        seen_metadata_only[dist_name] = metadata_only
        return real_pkg_ver(dist_name, import_name, metadata_only=metadata_only)

    monkeypatch.setattr(reproducibility, "_package_version", _spy_pkg_ver)

    arr = np.zeros((1, 3, 2, 16, 24), dtype=np.uint16)
    imp = ImagePlus.from_array("cells.tif", arr)
    imp.set_property("OME.ChannelNames", "DAPI\nGFP")
    imp.calibration.pixel_width = 0.325
    imp.calibration.pixel_height = 0.325
    imp.calibration.pixel_depth = 1.0
    imp.calibration.unit = "um"
    imp.calibration.frame_interval = 2.5
    imp.calibration.time_unit = "s"

    steps = [
        "Background subtraction (rolling ball radius 50 px)",
        {"name": "Gaussian Blur", "params": {"sigma": 1.5, "scaled": False}},
        {"command": "Threshold", "method": "Otsu"},
    ]
    extra = {"microscope": "Confocal-A", "z_count": np.int64(3)}

    pyside_before = "PySide6" in sys.modules

    text1 = reproducibility.generate_methods_text(
        images=imp, steps=steps, extra=extra, clock=lambda: fixed
    )
    text2 = reproducibility.generate_methods_text(
        images=[imp], steps=steps, extra=extra, clock=lambda: fixed
    )
    assert text1 == text2

    assert f"Fijera (version {pyfiji.__version__}" in text1
    assert f"numpy {np.__version__}" in text1
    assert "2026-06-01T12:30:00Z" in text1
    assert "QUAREP-LiMi" in text1

    # Image metadata details
    assert '"cells.tif"' in text1
    assert "24x16 px" in text1
    assert "2 channels [DAPI, GFP]" in text1
    assert "3 Z-slices" in text1
    assert "16-bit GRAY16" in text1
    assert "calibration 0.325x0.325x1 um" in text1
    assert "frame interval 2.5 s" in text1

    # Ordered steps & params
    assert "(1) Background subtraction (rolling ball radius 50 px)" in text1
    assert "(2) Gaussian Blur (scaled=False, sigma=1.5)" in text1
    assert "(3) Threshold (method=Otsu)" in text1

    # Extra provenance
    assert "microscope=Confocal-A" in text1
    assert "z_count=3" in text1

    # Optional & backend packages must remain metadata_only=True
    for dist_name, _ in reproducibility._OPTIONAL_PACKAGES + reproducibility._BACKEND_PACKAGES:
        assert seen_metadata_only[dist_name] is True
    assert ("PySide6" in sys.modules) == pyside_before


def test_generate_methods_text_minimal_and_validation() -> None:
    fixed = datetime.datetime(2026, 1, 2, 3, 4, 5)
    out = reproducibility.generate_methods_text(clock=lambda: fixed)
    assert "2026-01-02T03:04:05Z" in out
    assert "Input data comprised" not in out
    assert "Processing steps were applied" not in out
    assert re.search(r"Python \d+\.\d+\.\d+", out)

    with pytest.raises(TypeError, match="ImagePlus"):
        reproducibility.generate_methods_text(images=[np.zeros((4, 4))])
    with pytest.raises(TypeError, match="steps must be an iterable"):
        reproducibility.generate_methods_text(steps="single string")
    with pytest.raises(TypeError, match="Each step"):
        reproducibility.generate_methods_text(steps=[123])  # type: ignore[list-item]
    with pytest.raises(TypeError, match="extra must be a mapping"):
        reproducibility.generate_methods_text(extra=["not", "a", "mapping"])  # type: ignore[arg-type]


def test_cli_cite_default_bibtex_text_and_errors(capsys: pytest.CaptureFixture[str]) -> None:
    rc_default = cli.main(["--cite"], prog="fijera", brand="Fijera")
    assert rc_default == 0
    out_default = capsys.readouterr().out.strip()
    assert out_default.startswith("@software{")
    assert f"version = {{{pyfiji.__version__}}}" in out_default

    rc_bib = cli.main(["--cite", "bibtex"], prog="fijera", brand="Fijera")
    assert rc_bib == 0
    assert capsys.readouterr().out.strip() == out_default

    rc_text = cli.main(["--cite", "text"], prog="fijera", brand="Fijera")
    assert rc_text == 0
    out_text = capsys.readouterr().out.strip()
    assert "Seeber" in out_text
    assert f"Fijera (version {pyfiji.__version__})" in out_text

    with pytest.raises(SystemExit) as exc_bad:
        cli.main(["--cite", "mla"], prog="fijera", brand="Fijera")
    assert exc_bad.value.code == 2
    assert "invalid choice: 'mla'" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_json:
        cli.main(["--cite", "--json"], prog="fijera", brand="Fijera")
    assert exc_json.value.code == 2
    assert "--json requires --info or --list-plugins" in capsys.readouterr().err

    with pytest.raises(SystemExit) as exc_combo:
        cli.main(["--cite", "--eval", "1+1"], prog="fijera", brand="Fijera")
    assert exc_combo.value.code == 2
    assert "--cite cannot be combined with --eval" in capsys.readouterr().err


def test_reproducibility_verifier_edge_cases(tmp_path: pathlib.Path) -> None:
    cff = tmp_path / "CITATION.cff"
    cff.write_text(
        "cff-version: 1.2.0\n"
        'title: "   "\n'
        'version: " "\n'
        'license: "MIT & BSD 100%"\n'
        'doi: "https://doi.org/10.5281/zenodo.12345"\n'
        'repository-code: "https://example.org/{x}#frag"\n'
        "date-released: not-a-date\n"
        "authors:\n"
        '  - orcid: "0000-0001-2345-6789"\n'
        '  - given-names: "Ada"\n'
        '  - given-names: "Grace"\n'
        '    family-names: "Hopper"\n',
        encoding="utf-8",
    )
    bib = reproducibility.format_citation(style="bibtex", cff_path=cff)
    assert "@software{ada_fijera," in bib
    assert r"license = {MIT \& BSD 100\%}" in bib
    assert r"url = {https://example.org/\{x\}\#frag}" in bib
    assert "doi = {10.5281/zenodo.12345}" in bib
    assert "year =" not in bib
    assert "author = {Ada and Hopper, Grace}" in bib

    txt = reproducibility.format_citation(style="text", cff_path=cff)
    assert txt.startswith("Ada and Grace Hopper.")
    assert "https://doi.org/10.5281/zenodo.12345." in txt
    assert "https://doi.org/https://" not in txt

    # Directory path falls back cleanly
    assert "@software{" in reproducibility.format_citation(style="bibtex", cff_path=tmp_path)

    # Mapping steps rejected
    with pytest.raises(TypeError, match="Mapping"):
        reproducibility.generate_methods_text(steps={"name": "Blur"})  # type: ignore[arg-type]

    # Non-finite calibration, np.floating, and empty 0x0 image
    imp = ImagePlus.from_array("empty.tif", np.zeros((0, 0), dtype=np.uint8))
    imp.calibration.pixel_width = float("nan")
    imp.calibration.frame_interval = float("inf")
    msg = reproducibility.generate_methods_text(
        images=[imp],
        steps=["  ", {}, {"name": "Scale", "params": {"gain": np.float64(1.0)}}],
        extra={"threshold": np.float64(2.0)},
        clock=lambda: datetime.datetime(2026, 1, 2, 3, 4, 5),
    )
    assert "calibration unspecified" in msg
    assert "frame interval inf" not in msg
    assert "gain=1)" in msg
    assert "threshold=2." in msg or "threshold=2" in msg
    assert "1.0" not in msg.split("Additional provenance")[1]
