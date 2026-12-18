"""`tools/affine_fit_survey.py`: `findings()` clean on the committed tables, one planted fault
per tag, the `--check` decline, and every `missing_inputs` branch. Pure offline: no Fiji, no
scipy/skimage/cv2, no specimen."""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import affine_fit_survey as af

HEADER = "group\tsubject\tkey\tvalue\n"


@pytest.fixture(autouse=True)
def empty_dump(tmp_path, monkeypatch):
    dump = tmp_path / "dump"
    dump.mkdir()
    monkeypatch.setattr(af, "DUMP", dump)
    monkeypatch.setattr(af, "SPECIMEN", tmp_path / "hel1.tif")
    monkeypatch.setattr(af, "REPO", tmp_path)
    return dump


def _tags(found):
    return {f.split(":", 1)[0] for f in found}


def test_clean_findings():
    assert af.findings() == []


def test_check_declines_without_inputs(capsys):
    assert af.main(["--check"]) == 0
    assert "DECLINED fit:" in capsys.readouterr().out


def test_missing_inputs_branches(tmp_path, monkeypatch, empty_dump):
    specimen = tmp_path / "hel1.tif"
    monkeypatch.setattr(af, "SPECIMEN", specimen)
    monkeypatch.setattr(af, "REPO", tmp_path)  # missing_inputs prints DUMP relative to REPO
    assert "hel1.tif is not in this checkout" in af.missing_inputs(None)

    specimen.write_bytes(b"")
    assert "raw planes are absent" in af.missing_inputs(None)

    for name in af.REQUIRED_DUMPS:
        (empty_dump / name).write_bytes(b"")
    assert "no --port-mapping" in af.missing_inputs(None)
    assert "names no file" in af.missing_inputs(str(tmp_path / "nope.json"))

    mapping = tmp_path / "m.json"
    mapping.write_text("{}", encoding="utf-8")
    assert af.missing_inputs(str(mapping)) is None


def test_missing_out(tmp_path):
    found = af.findings(out_tsv=tmp_path / "absent.tsv")
    assert _tags(found) == {"missing-out"}


def test_malformed_out(tmp_path):
    out = tmp_path / "out.tsv"
    out.write_text("wrong\theader\n", encoding="utf-8")
    found = af.findings(out_tsv=out, measured_text=out.read_text(encoding="utf-8"))
    assert _tags(found) == {"malformed-out"}


def test_probe_threw(tmp_path, monkeypatch):
    probe = tmp_path / "probe.tsv"
    probe.write_text(HEADER + "env\t-\tTHREW\tboom\nenv\t-\tDONE\t1\n", encoding="utf-8")
    monkeypatch.setattr(af, "PROBE_TSV", probe)
    assert _tags(af.findings()) == {"probe-threw"}


def test_probe_incomplete(tmp_path, monkeypatch):
    probe = tmp_path / "probe.tsv"
    probe.write_text(HEADER, encoding="utf-8")
    monkeypatch.setattr(af, "PROBE_TSV", probe)
    assert _tags(af.findings()) == {"probe-incomplete"}


def test_drift(tmp_path):
    out = tmp_path / "out.tsv"
    out.write_text(HEADER + "a\tb\tc\td\n", encoding="utf-8")
    found = af.findings(out_tsv=out, measured_text=HEADER + "a\tb\tc\te\n")
    assert _tags(found) == {"drift"}
