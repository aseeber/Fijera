"""Edge contracts for `pyfiji.ext.doctor`: lexer, extension matching, backend simulation."""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

from pyfiji.ext import doctor


def _opens(text):
    return [f for f in doctor.check_macro_text(text)["findings"] if f["kind"] == "open"]


def test_unterminated_block_comment_suppresses_open_and_terminates():
    report = doctor.check_macro_text('/* never closed\nopen("a.tif");\n')
    assert report["findings"] == []
    assert report["counts"] == {}
    assert report["ok"] is True


def test_unterminated_string_swallows_only_to_end_of_line():
    found = _opens('"abc\nopen("next.tif");')
    assert len(found) == 1
    assert found[0]["line"] == 2
    assert found[0]["target"] == "next.tif"
    assert found[0]["status"] == "supported"


def test_open_with_variable_is_dynamic_not_unsupported():
    report = doctor.check_macro_text("open(path);")
    (f,) = report["findings"]
    assert f["status"] == "dynamic"
    assert f["target"] is None
    assert f["extension"] is None
    assert report["ok"] is False


def test_longest_match_prefers_compound_extension():
    assert doctor._match_extension("x.ome.tif") == ".ome.tif"
    assert doctor._match_extension("x.tif") == ".tif"
    assert doctor._match_extension("x.nii.gz") == ".nii.gz"


def test_tar_gz_classification_is_unrecognized():
    assert doctor._match_extension("a.tar.gz") is None
    (f,) = _opens('open("a.tar.gz");')
    assert f["status"] == "unrecognized"
    assert f["extension"] is None


def test_uppercase_extensions_match_lowercased():
    assert doctor._match_extension("A.TIF") == ".tif"
    assert doctor._match_extension("A.OME.TIF") == ".ome.tif"
    (f,) = _opens('open("A.OME.TIF");')
    assert f["extension"] == ".ome.tif"
    assert f["status"] == "supported"


def test_mixed_path_separators_do_not_affect_extension():
    (f,) = _opens('open("C:\\\\data/sub\\\\img.tif");')
    assert f["extension"] == ".tif"
    assert f["status"] == "supported"


@pytest.mark.parametrize("text", ["", "   \n\t \r\n  "])
def test_empty_and_whitespace_macro(text):
    report = doctor.check_macro_text(text)
    assert report["findings"] == []
    assert report["ok"] is True
    out = doctor.format_doctor_text(report)
    assert "(no run() or open() calls found)" in out
    assert "summary: nothing to check" in out


def test_missing_backend_reports_needs_extra(monkeypatch):
    monkeypatch.setattr(doctor, "_backend_available", lambda ext, module: False)
    (f,) = _opens('open("a.nd2");')
    assert f["status"] == "needs_extra"
    assert "'nd2'" in f["message"]
    (c,) = _opens('open("a.czi");')
    assert c["status"] == "needs_extra"
    assert "'pylibCZIrw' or 'czifile'" in c["message"]


@pytest.mark.parametrize(
    ("macro", "extras"),
    [
        ('open("foo.h5");', "science"),
        ('open("foo.nd2");', "formats"),
        ('open("foo.h5"); open("foo.ims"); open("foo.nd2");', "formats,science"),
        ('open("foo.vsi");', ""),
    ],
)
def test_doctor_footer_recommends_only_needed_reader_extras(monkeypatch, macro, extras):
    monkeypatch.setattr(doctor, "_backend_available", lambda ext, module: False)
    report = doctor.check_macro_text(macro)
    footer = doctor.format_doctor_text(report).splitlines()[-1]
    if extras:
        assert footer.count("pip install") == 1
        assert footer.endswith(f'pip install "fijera[{extras}]"')
    else:
        assert "pip install" not in footer


def test_present_backend_reports_supported(monkeypatch):
    seen = []

    def fake(ext, module):
        seen.append((ext, module))
        return module == "czifile"

    monkeypatch.setattr(doctor, "_backend_available", fake)
    (c,) = _opens('open("a.czi");')
    assert c["status"] == "supported"
    assert "'czifile'" in c["message"]
    assert seen == [(".czi", "pylibCZIrw.czi"), (".czi", "czifile")]


def test_backend_available_false_when_find_spec_finds_nothing(monkeypatch):
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: None)
    assert doctor._backend_available(".nd2", "nd2") is False
    monkeypatch.setattr(doctor.importlib.util, "find_spec", lambda name: object())
    assert doctor._backend_available(".nd2", "nd2") is True


def test_format_doctor_text_is_deterministic_and_ordered():
    text = 'open("b.vsi");\nrun("TrackMate");\nopen("a.tif");\n'
    report = doctor.check_macro_text(text, source="m.ijm")
    first = doctor.format_doctor_text(report)
    assert doctor.format_doctor_text(report) == first
    assert first == doctor.format_doctor_text(doctor.check_macro_text(text, source="m.ijm"))
    pos = [first.index(s) for s in ("line    1", "line    2", "line    3", "summary:")]
    assert pos == sorted(pos)


def test_doctor_does_not_import_pyside6():
    src = pathlib.Path(doctor.__file__).resolve().parents[2]
    code = (
        "import sys\n"
        "from pyfiji.ext import doctor\n"
        "r = doctor.check_macro_text('open(\"a.tif\");')\n"
        "doctor.format_doctor_text(r)\n"
        "assert 'PySide6' not in sys.modules\n"
    )
    env = dict(os.environ, PYTHONPATH=str(src))
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
