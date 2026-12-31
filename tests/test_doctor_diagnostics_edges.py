"""Edge contracts for `pyfiji.ext.doctor`: lexer, extension matching, backend simulation."""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
import tempfile

import pytest

from pyfiji import __main__ as cli
from pyfiji.ext import doctor


def _opens(text):
    return [f for f in doctor.check_macro_text(text)["findings"] if f["kind"] == "open"]


@pytest.mark.parametrize("in_place", [True, False])
def test_rewrite_cli_refuses_mixed_file_without_touching_input(tmp_path, capsys, in_place):
    macro = tmp_path / "mixed.ijm"
    original = (
        '// café\r\n'
        'run("Bio-Formats Importer", "open=/a.nd2");\r\n'
        'run("Bio-Formats Importer", "open=[" + p + "] series_2");\r\n'
        'run("Bio-Formats Importer");\r\n'
    ).encode()
    macro.write_bytes(original)
    alias = tmp_path / "sub" / ".." / macro.name
    (tmp_path / "sub").mkdir()
    output = ["--in-place"] if in_place else ["-o", str(alias)]
    rc = cli.main(["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", "--json", *output])
    assert macro.read_bytes() == original
    assert rc == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["exit_code"] == 1
    (item,) = payload["rewrites"]
    assert item["rewritten_count"] == 1
    assert item["skipped_count"] == 2
    assert [skip["line"] for skip in item["skipped"]] == [3, 4]
    assert item["skipped"][0]["unsafe_options"] == ["series_2"]
    assert "open=" in item["skipped"][1]["reason"]


@pytest.mark.parametrize("in_place", [True, False])
def test_rewrite_cli_refuses_hidden_series_in_unbracketed_path(tmp_path, capsys, in_place):
    macro = tmp_path / "hidden.ijm"
    original = (
        b'run("Bio-Formats Importer", "open=/safe.nd2");\r\n'
        b'opts = "a.nd2 series_2"; run("Bio-Formats Importer", "open=" + opts);\r\n'
    )
    macro.write_bytes(original)
    target = tmp_path / "output.ijm"
    flags = ["--in-place"] if in_place else ["-o", str(target)]
    rc = cli.main(["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", *flags])
    assert rc == 1
    assert macro.read_bytes() == original
    assert not target.exists()
    assert "unbracketed dynamic open=" in capsys.readouterr().err


@pytest.mark.parametrize("unsafe", [
    r'run("Bio-Formats Importer", "open=/a.nd2\040series_2");',
    'opts = " series_2"; dir = "a.nd2"; run("Bio-Formats Importer", "open=" + dir + opts);',
    'run("Bio-Formats " + "Importer", "open=/a.nd2 series_2");',
    'run("Bio-Formats " + kind, "open=/a.nd2");',
])
def test_rewrite_cli_blocks_mixed_file_with_disguised_importer(tmp_path, capsys, unsafe):
    macro = tmp_path / "mixed.ijm"
    original = f'run("Bio-Formats Importer", "open=/safe.nd2");\r\n{unsafe}\r\n'.encode()
    macro.write_bytes(original)
    rc = cli.main(["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", "--in-place", "--json"])
    assert rc == 1
    assert macro.read_bytes() == original
    (item,) = json.loads(capsys.readouterr().out)["rewrites"]
    assert item["rewritten_count"] == 1
    assert [skip["line"] for skip in item["skipped"]] == [2]


@pytest.mark.parametrize("in_place", [True, False])
def test_rewrite_cli_stages_complete_sibling_and_cleans_up_failed_replace(
    tmp_path, monkeypatch, capsys, in_place,
):
    macro = tmp_path / "input.ijm"
    original = b'run("Bio-Formats Importer", "open=/a.nd2");\r\n'
    macro.write_bytes(original)
    target = macro if in_place else tmp_path / "output.ijm"
    if not in_place:
        target.write_bytes(b"previous output")
    previous = target.read_bytes()
    flags = ["--in-place"] if in_place else ["-o", str(target)]

    def fail_replace(src, dst):
        staged = pathlib.Path(src)
        assert pathlib.Path(dst) == target
        assert staged.parent == target.parent and staged not in (macro, target)
        assert staged.read_bytes() == b'open("/a.nd2");\n'
        assert target.read_bytes() == previous
        raise OSError("simulated replacement failure")

    monkeypatch.setattr(os, "replace", fail_replace)
    rc = cli.main(["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", *flags])
    assert rc == 1
    assert "simulated replacement failure" in capsys.readouterr().err
    assert macro.read_bytes() == original
    assert target.read_bytes() == previous
    assert set(tmp_path.iterdir()) == {macro, target}


def test_rewrite_cli_partial_write_does_not_replace_any_input(tmp_path, monkeypatch, capsys):
    macros = [tmp_path / "first.ijm", tmp_path / "second.ijm"]
    original = b'run("Bio-Formats Importer", "open=/a.nd2");\r\n'
    for macro in macros:
        macro.write_bytes(original)
    create_temp = tempfile.NamedTemporaryFile
    staged = []

    def simulate_disk_full(*args, **kwargs):
        stream = create_temp(*args, **kwargs)
        staged.append(stream.name)
        if len(staged) == 2:
            write = stream.write

            def partial_write(text):
                write(text[:3])
                raise OSError("disk full")

            stream.write = partial_write
        return stream

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", simulate_disk_full)
    rc = cli.main(["--no-prefs", "--doctor", *map(str, macros), "--rewrite-bioformats", "--in-place"])
    assert rc == 1
    assert "disk full" in capsys.readouterr().err
    assert len(set(staged)) == 2
    assert all(macro.read_bytes() == original for macro in macros)
    assert set(tmp_path.iterdir()) == set(macros)


def test_rewrite_cli_reports_all_skips_before_writing_any_file(tmp_path, capsys):
    safe = tmp_path / "safe.ijm"
    safe_src = b'run("Bio-Formats Importer", "open=/a.nd2");\r\n'
    safe.write_bytes(safe_src)
    unsafe = tmp_path / "unsafe.ijm"
    unsafe_src = (
        b'run("Bio-Formats Importer", "open=/a.nd2 split_channels");\r\n'
        b'run("Bio-Formats Importer", "crop open=/b.nd2 c_begin_1=1 c_end_1=2");\r\n'
        b'run("Bio-Formats Importer", "open=" + p + " use_virtual_stack");\r\n'
        b'run("Bio-Formats Importer", opts);\r\n'
    )
    unsafe.write_bytes(unsafe_src)
    rc = cli.main([
        "--no-prefs", "--doctor", str(safe), str(unsafe), "--rewrite-bioformats", "--in-place",
    ])
    assert rc == 1
    assert safe.read_bytes() == safe_src
    assert unsafe.read_bytes() == unsafe_src
    captured = capsys.readouterr()
    assert "rewrote" not in captured.out
    for expected in ("line 1", "line 2", "line 3", "line 4", "split_channels", "crop",
                     "c_begin_1=1", "c_end_1=2", "use_virtual_stack", "opts",
                     "api.open_image(path, scene=..., virtual=...)"):
        assert expected in captured.err


@pytest.mark.parametrize("output", ["--in-place", "-o"])
@pytest.mark.parametrize("args", [
    ', "open=/a.nd2 series_2"', ', "open=/a.nd2 split_channels"',
    ', "open=/a.nd2 c_begin_1=1 c_end_1=2"', ', "open=/a.nd2 specify_range"',
    ', "open=/a.nd2 open_all_series"', ', "open=/a.nd2 crop"',
    ', "open=/a.nd2 use_virtual_stack"', ', "series_2 open=/a.nd2"',
    ', "open=/a.nd2 open=/b.nd2"', ', opts', '',
])
def test_rewrite_cli_refuses_unsafe_only_file(tmp_path, capsys, output, args):
    macro = tmp_path / "unsafe.ijm"
    original = f'run("Bio-Formats Importer"{args});\r\n'.encode()
    macro.write_bytes(original)
    flags = [output, str(macro)] if output == "-o" else [output]
    rc = cli.main(["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", *flags])
    assert rc == 1
    assert macro.read_bytes() == original
    assert "line 1" in capsys.readouterr().err


@pytest.mark.parametrize("json_output", [False, True])
def test_rewrite_cli_refuses_invalid_utf8(tmp_path, capsys, json_output):
    macro = tmp_path / "invalid.ijm"
    original = b'// \xff\nrun("Bio-Formats Importer", "open=/a.nd2");\n'
    macro.write_bytes(original)
    argv = ["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats", "--in-place"]
    rc = cli.main(argv + (["--json"] if json_output else []))
    assert rc == 1
    assert macro.read_bytes() == original
    captured = capsys.readouterr()
    assert "UTF-8" in captured.err
    if json_output:
        payload = json.loads(captured.out)
        assert payload["ok"] is False
        assert payload["exit_code"] == 1
        assert payload["errors"][0]["kind"] == "UnicodeDecodeError"


def test_rewrite_cli_reports_skips_even_when_another_file_is_unreadable(tmp_path, capsys):
    invalid = tmp_path / "invalid.ijm"
    invalid.write_bytes(b"\xff")
    unsafe = tmp_path / "unsafe.ijm"
    unsafe.write_bytes(b'run("Bio-Formats Importer", "open=/a.nd2 series_2");\n')
    rc = cli.main([
        "--no-prefs", "--doctor", str(invalid), str(unsafe), "--rewrite-bioformats", "--json",
    ])
    assert rc == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["errors"][0]["kind"] == "UnicodeDecodeError"
    assert payload["rewrites"][0]["skipped"][0]["unsafe_options"] == ["series_2"]


def test_rewrite_cli_safe_output_and_json(tmp_path, capsys):
    macro = tmp_path / "safe.ijm"
    original = (
        'run("Bio-Formats Importer", "open=/a.nd2");\n'
        'run("Bio-Formats Importer", "open=[/a.nd2] autoscale color_mode=Default view=Hyperstack");\n'
        'run("Bio-Formats Importer", "open=[" + p + "] autoscale");\n'
    )
    macro.write_text(original, encoding="utf-8")
    expected = 'open("/a.nd2");\nopen("/a.nd2");\nopen(p);\n'
    target = tmp_path / "out" / "safe.ijm"
    argv = ["--no-prefs", "--doctor", str(macro), "--rewrite-bioformats"]
    assert cli.main(argv) == 0
    assert capsys.readouterr().out == expected
    assert cli.main([*argv, "-o", str(target), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["exit_code"] == 0
    (item,) = payload["rewrites"]
    assert item["rewritten_count"] == 3
    assert item["skipped_count"] == 0
    assert item["skipped"] == []
    assert target.read_bytes() == expected.encode("utf-8")
    assert macro.read_text(encoding="utf-8") == original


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
        ('open("foo.lif");', "lif-gpl"),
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
        if extras == "lif-gpl":
            assert "GPLv3" in footer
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
