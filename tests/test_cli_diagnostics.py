"""Display-free CLI diagnostic flags (`--info`, `--list-plugins`, `--json`).

Verifies `src/pyfiji/__main__.py` environment reporting and plugin discovery across
subprocess and in-process invocations without importing `PySide6.QtWidgets` or opening
any window.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
import pathlib
import platform
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from pyfiji import __main__ as entry, __version__
from pyfiji.ext import readers

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _worktree_env() -> dict[str, str]:
    env = os.environ.copy()
    existing = env.get("PYTHONPATH", "")
    src_str = str(SRC_ROOT)
    if existing:
        parts = existing.split(os.pathsep)
        if src_str not in parts:
            env["PYTHONPATH"] = src_str + os.pathsep + existing
    else:
        env["PYTHONPATH"] = src_str
    return env


def _run_concurrently(argvs: list[list[str]], env: dict[str, str], timeout: int) -> list:
    """Run independent subprocesses in a bounded pool; results keep input order."""

    def _one(argv: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(
            argv,
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(_one, argvs))


def _make_synthetic_ij_dir(root: pathlib.Path) -> pathlib.Path:
    """Create a synthetic ImageJ root with valid and ignored `pyfiji.config` entries."""
    plugins_dir = root / "plugins"
    alpha_dir = plugins_dir / "alpha_plugin"
    beta_dir = plugins_dir / "beta_plugin"
    dotted_dir = plugins_dir / "bad.dotted"
    nested_dir = plugins_dir / "alpha_plugin" / "nested"
    no_cfg_dir = plugins_dir / "empty_dir"

    for d in (alpha_dir, beta_dir, dotted_dir, nested_dir, no_cfg_dir):
        d.mkdir(parents=True, exist_ok=True)

    (alpha_dir / "pyfiji.config").write_text(
        'Plugins>Alpha, "Run Alpha", mod.Alpha\n', encoding="utf-8"
    )
    (beta_dir / "pyfiji.config").write_text(
        'Plugins>Beta, "Run Beta", mod.Beta\n', encoding="utf-8"
    )
    # Misplaced top-level pyfiji.config, dotted directory, and two-level-deep config must be ignored.
    (plugins_dir / "pyfiji.config").write_text('"Shared", mod.Shared\n', encoding="utf-8")
    (dotted_dir / "pyfiji.config").write_text('"Dotted", mod.Dotted\n', encoding="utf-8")
    (nested_dir / "pyfiji.config").write_text('"Nested", mod.Nested\n', encoding="utf-8")
    return root


def test_help_lists_diagnostic_flags(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    for flag in ("--info", "--list-plugins", "--json"):
        assert flag in out


def test_json_requires_info_or_list_plugins(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--json"])
    assert exc.value.code == 2
    assert "--json requires --info or --list-plugins" in capsys.readouterr().err


def test_info_and_list_plugins_are_mutually_exclusive(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--info", "--list-plugins"])
    assert exc.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def test_info_in_process_human_and_json(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "ij_home")
    fake_ep = SimpleNamespace(name="sample_ep", value="sample_pkg.plugin:register", group="pyfiji.plugins")

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "pyfiji.plugins" else []

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())

    def _forbid(*args, **kwargs):
        raise AssertionError("prefs.load / QApplication must not run for --info")

    monkeypatch.setattr("pyfiji.ij1.prefs.load", _forbid)

    rc_text = entry.main(["--ijpath", str(ij_root), "--info"])
    assert rc_text == 0
    text_out = capsys.readouterr().out
    assert f"PyFiji {__version__}" in text_out
    assert f"Python: {platform.python_version()}" in text_out
    assert sys.platform in text_out
    assert "Qt:" in text_out
    for pkg in ("numpy", "tifffile", "Pillow", "simplejpeg", "imagecodecs"):
        assert pkg in text_out
    for pkg in ("nd2", "pylibczirw", "czifile", "zarr"):
        assert any(pkg in line and "fijera[formats]" in line for line in text_out.splitlines())
    lif_line = next(line for line in text_out.splitlines() if "readlif" in line)
    assert "fijera[lif-gpl]" in lif_line and "GPLv3" in lif_line
    assert "fijera[formats]" not in lif_line
    assert "sample_ep" in text_out
    assert "alpha_plugin" in text_out
    assert "beta_plugin" in text_out

    rc_json = entry.main(["--ijpath", str(ij_root), "--info", "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["pyfiji_version"] == __version__
    assert payload["python_version"] == platform.python_version()
    assert sys.platform in payload["platform"]
    assert platform.platform() in payload["platform"]
    assert set(payload["qt"]) == {"package", "installed", "version"}
    assert set(payload["codecs"]) == {"numpy", "tifffile", "Pillow", "simplejpeg", "imagecodecs"}
    assert set(payload["optional_formats"]) == {"nd2", "pylibczirw", "czifile", "readlif", "zarr"}
    lif = payload["optional_formats"]["readlif"]
    assert lif["extensions"] == [".lif"]
    assert isinstance(lif["installed"], bool)
    assert lif["extra"] == "lif-gpl"
    assert lif["license"] == "GPLv3"
    assert payload["supported_extensions"] == list(readers.supported_extensions())
    assert payload["entry_point_plugins"] == ["sample_ep"]
    assert payload["directory_plugins"] == ["alpha_plugin", "beta_plugin"]
    assert payload["plugins_dir"] == str(ij_root / "plugins")


def test_probe_qt_handles_missing_and_fallback_metadata(monkeypatch):
    def _only_pyside6(name: str) -> str:
        if name == "PySide6":
            return "6.8.0"
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", _only_pyside6)
    assert entry._probe_qt() == {"package": "PySide6", "installed": True, "version": "6.8.0"}

    def _none_installed(name: str) -> str:
        raise importlib.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(importlib.metadata, "version", _none_installed)
    monkeypatch.setattr(entry.importlib.util, "find_spec", lambda _name: None)
    assert entry._probe_qt() == {"package": None, "installed": False, "version": None}


def test_list_plugins_in_process_respects_ijpath_and_entry_points(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "ij_home")
    fake_ep = SimpleNamespace(name="pip_plug", value="pip_plug.ext:Plugin", group="pyfiji.plugins")

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "pyfiji.plugins" else []

    monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())

    rc_text = entry.main(["--ijpath", str(ij_root), "--list-plugins"])
    assert rc_text == 0
    text_out = capsys.readouterr().out
    expected_plugins_dir = str(ij_root / "plugins")
    assert expected_plugins_dir in text_out
    assert "alpha_plugin" in text_out
    assert "beta_plugin" in text_out
    assert "pip_plug = pip_plug.ext:Plugin" in text_out
    assert "bad.dotted" not in text_out

    # Passing the `plugins/` directory itself (ending in `plugins`) is also supported cleanly.
    rc_json = entry.main(["--ijpath", f"{expected_plugins_dir}{os.sep}", "--list-plugins", "--json"])
    assert rc_json == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["plugins_dir"] == expected_plugins_dir
    assert payload["directory_plugins"] == [
        {
            "name": "alpha_plugin",
            "config": str(ij_root / "plugins" / "alpha_plugin" / "pyfiji.config"),
        },
        {
            "name": "beta_plugin",
            "config": str(ij_root / "plugins" / "beta_plugin" / "pyfiji.config"),
        },
    ]
    assert payload["entry_point_plugins"] == [
        {"name": "pip_plug", "value": "pip_plug.ext:Plugin"}
    ]


def test_list_plugins_with_local_cwd_plugins_and_missing_ijpath(tmp_path, capsys, monkeypatch):
    ij_root = _make_synthetic_ij_dir(tmp_path / "cwd_ij")
    monkeypatch.chdir(ij_root)

    rc = entry.main(["--list-plugins", "--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["plugins_dir"] == str(ij_root / "plugins")
    assert [d["name"] for d in payload["directory_plugins"]] == ["alpha_plugin", "beta_plugin"]

    missing_dir = tmp_path / "does_not_exist"
    rc_missing = entry.main(["--ijpath", str(missing_dir), "--list-plugins", "--json"])
    assert rc_missing == 0
    missing_payload = json.loads(capsys.readouterr().out)
    assert missing_payload["plugins_dir"] is None
    assert missing_payload["directory_plugins"] == []


def test_subprocess_cli_info_and_list_plugins(tmp_path):
    ij_root = _make_synthetic_ij_dir(tmp_path / "sub_ij")
    env = _worktree_env()

    info_proc, info_json_proc, list_proc, list_json_proc = _run_concurrently(
        [
            [sys.executable, "-m", "pyfiji", "--info"],
            [sys.executable, "-m", "pyfiji", "--info", "--json"],
            [sys.executable, "-m", "pyfiji", "--list-plugins"],
            [
                sys.executable, "-m", "pyfiji", "--ijpath", str(ij_root),
                "--list-plugins", "--json",
            ],
        ],
        env,
        30,
    )
    assert info_proc.returncode == 0, info_proc.stderr
    assert f"PyFiji {__version__}" in info_proc.stdout
    assert "Supported extensions:" in info_proc.stdout

    assert info_json_proc.returncode == 0, info_json_proc.stderr
    info_data = json.loads(info_json_proc.stdout)
    assert info_data["pyfiji_version"] == __version__
    assert info_data["supported_extensions"] == list(readers.supported_extensions())
    assert info_data["codecs"]["numpy"]["installed"] is True

    assert list_proc.returncode == 0, list_proc.stderr
    assert "Directory plugins (pyfiji.config):" in list_proc.stdout
    assert "Entry-point plugins (pyfiji.plugins):" in list_proc.stdout

    assert list_json_proc.returncode == 0, list_json_proc.stderr
    list_data = json.loads(list_json_proc.stdout)
    assert list_data["plugins_dir"] == str(ij_root / "plugins")
    assert [p["name"] for p in list_data["directory_plugins"]] == [
        "alpha_plugin",
        "beta_plugin",
    ]
    for item in list_data["directory_plugins"]:
        assert item["config"].endswith(f"{os.sep}pyfiji.config")


@pytest.mark.parametrize(
    "argv",
    [
        ["--info"],
        ["--info", "--json"],
        ["--list-plugins"],
        ["--list-plugins", "--json"],
        ["--version"],
    ],
)
def test_diagnostic_and_version_flags_never_import_qt_widgets(argv):
    probe = (
        "import sys\n"
        "from pyfiji.__main__ import main\n"
        "try:\n"
        f"    rc = main({argv!r})\n"
        "except SystemExit as exc:\n"
        "    rc = exc.code\n"
        "assert rc == 0, rc\n"
        "assert 'PySide6.QtWidgets' not in sys.modules, list(sys.modules)\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=str(REPO_ROOT),
        env=_worktree_env(),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"argv={argv!r} stderr={proc.stderr!r} stdout={proc.stdout!r}"


# --- `--doctor`: static .ijm compatibility preflight ---------------------------------

CLEAN_MACRO = (
    'run("Gaussian Blur...", "sigma=2");\n'
    'run("Analyze Particles...", "size=0-Infinity display clear");\n'
)

MIXED_MACRO = (
    '// run("TrackMate");\n'
    'run("Bio-Formats Importer", "open=/data/cell.nd2 autoscale");\n'
    'run("Bio-Formats Importer", "open=/data/slide.vsi");\n'
    'run("TrackMate");\n'
    '/* a block comment\n'
    '   run("Labkit");\n'
    '*/\n'
    'open("/data/stack.ome.tif");\n'
    'run("No Such Command Anywhere");\n'
)

SCANNER_MACRO = (
    """s = 'run("Missing"); open("ignored.vsi")';\n"""
    r's = "run(\"Missing\"); open(\"ignored.vsi\")";' "\n"
    r"""s = 'It\'s run("Missing")';""" "\n"
    '// run("Missing");\n'
    '/* a block comment\n'
    '   run("Missing");\n'
    '*/\n'
    'run /* command */ (\n'
    '''    'Gaussian Blur...', "sigma=2");\n'''
    r'open("http://host/quoted\"name.tif", 1);' "\n"
    'run(cmd);\n'
    'open("a.tif" + suffix);\n'
    'open(makePath("b.tif"));\n'
    'run("Gaussian Blur...", "sigma=" + sigma);\n'
    'File.open("out.txt");\n'
)


def _by_line(report):
    return {f["line"]: f for f in report["findings"]}


def test_doctor_clean_macro_is_all_supported():
    from pyfiji.ext import doctor

    report = doctor.check_macro_text(CLEAN_MACRO, source="clean.ijm")

    assert report["ok"] is True
    assert report["source"] == "clean.ijm"
    assert [f["status"] for f in report["findings"]] == ["supported", "supported"]
    assert [f["target"] for f in report["findings"]] == [
        "Gaussian Blur...", "Analyze Particles...",
    ]
    assert report["counts"] == {"supported": 2}


def test_doctor_classifies_bioformats_plugins_and_formats():
    from pyfiji.ext import doctor

    report = doctor.check_macro_text(MIXED_MACRO, source="mixed.ijm")
    rows = _by_line(report)

    assert report["ok"] is False
    # Line 1 is a `//` comment, so `run("TrackMate")` there is invisible; the real
    # TrackMate call on line 4 is the only `fiji_jar_plugin` finding.
    assert 1 not in rows
    assert sorted(rows) == [2, 3, 4, 8, 9]

    assert rows[2]["status"] == "bioformats_plugin"
    assert "open(" in rows[2]["message"]
    assert ".nd2" in rows[2]["message"]

    assert rows[3]["status"] == "bioformats_plugin"
    assert ".vsi" in rows[3]["message"]

    assert rows[4]["status"] == "fiji_jar_plugin"
    assert rows[4]["target"] == "TrackMate"
    assert ".jar" in rows[4]["message"]

    assert rows[8]["kind"] == "open"
    assert rows[8]["extension"] == ".ome.tif"
    assert rows[8]["status"] == "supported"

    assert rows[9]["status"] == "unrecognized"
    assert rows[9]["target"] == "No Such Command Anywhere"

    assert report["counts"]["fiji_jar_plugin"] == 1


def test_doctor_does_not_strip_double_slash_inside_a_string_literal():
    from pyfiji.ext import doctor

    report = doctor.check_macro_text('open("http://host/img.tif");\n')

    assert [f["status"] for f in report["findings"]] == ["supported"]
    assert report["findings"][0]["target"] == "http://host/img.tif"


@pytest.mark.parametrize("newline", ["\n", "\r\n", "\r"])
def test_doctor_scans_only_code_and_reports_dynamic_calls(newline):
    from pyfiji.ext import doctor

    report = doctor.check_macro_text(SCANNER_MACRO.replace("\n", newline), source="scanner.ijm")

    assert report["source"] == "scanner.ijm"
    assert report["ok"] is False
    assert report["counts"] == {"supported": 3, "dynamic": 3}
    assert [(f["line"], f["kind"], f["status"], f["target"]) for f in report["findings"]] == [
        (8, "run", "supported", "Gaussian Blur..."),
        (10, "open", "supported", r'http://host/quoted\"name.tif'),
        (11, "run", "dynamic", None),
        (12, "open", "dynamic", None),
        (13, "open", "dynamic", None),
        (14, "run", "supported", "Gaussian Blur..."),
    ]
    rows = _by_line(report)
    assert rows[8]["options"] == "sigma=2"
    assert rows[10]["extension"] == ".tif"
    assert rows[12]["extension"] is None
    assert rows[14]["options"] is None
    assert rows[14]["dynamic_options"] is True
    assert "DYNAMIC   open(...)" in doctor.format_doctor_text(report)


@pytest.mark.parametrize(
    ("importable", "backend", "expected_attempts"),
    [
        ({"pylibCZIrw.czi"}, "pylibCZIrw", ["pylibCZIrw.czi"]),
        ({"czifile"}, "czifile", ["pylibCZIrw.czi", "czifile"]),
        ({"pylibCZIrw.czi", "czifile"}, "pylibCZIrw", ["pylibCZIrw.czi"]),
        ({"pylibCZIrw"}, None, ["pylibCZIrw.czi", "czifile"]),
    ],
)
def test_doctor_czi_probes_reader_backends(monkeypatch, importable, backend, expected_attempts):
    from pyfiji.ext import doctor

    attempts = []
    real_import = importlib.import_module

    def import_backend(name, *args, **kwargs):
        if name not in {"pylibCZIrw", "pylibCZIrw.czi", "czifile"}:
            return real_import(name, *args, **kwargs)
        attempts.append(name)
        if name not in importable:
            raise ImportError(name)
        return SimpleNamespace()

    monkeypatch.setattr(importlib, "import_module", import_backend)
    report = doctor.check_macro_text('open("stack.CZI");')

    assert attempts == expected_attempts
    (row,) = report["findings"]
    assert row["extension"] == ".czi"
    assert report["ok"] is (backend is not None)
    if backend is None:
        assert report["counts"] == {"needs_extra": 1}
        assert "'pylibCZIrw' or 'czifile'" in row["message"]
    else:
        assert report["counts"] == {"supported": 1}
        assert f"installed {backend!r} package" in row["message"]


def test_doctor_refusal_rows_name_their_refusal_class():
    from pyfiji.ext import doctor
    from pyfiji.ij1 import executer

    refused = [
        label for label, row in executer.COMMANDS.items()
        if isinstance(row[0], type) and issubclass(row[0], executer.REFUSALS)
    ]
    if not refused:
        pytest.skip("no refusal rows registered in this build")
    label = refused[0]
    report = doctor.check_macro_text('run("' + label.strip() + '");\n')

    assert report["findings"][0]["status"] == "refuses"
    assert any(
        cls.__name__ in report["findings"][0]["message"] for cls in executer.REFUSALS
    )


def test_doctor_check_macro_files_and_text_format(tmp_path):
    from pyfiji.ext import doctor

    one = tmp_path / "one.ijm"
    one.write_text(MIXED_MACRO, encoding="utf-8")
    report = doctor.check_macro_files([one])

    assert report["ok"] is False
    assert report["errors"] == []
    assert len(report["files"]) == 1
    assert report["counts"]["fiji_jar_plugin"] == 1
    text = doctor.format_doctor_text(report, prog="fijera")
    assert "TrackMate" in text
    assert "summary:" in text
    assert str(one) in text


@pytest.mark.parametrize("prog", ["fijera", "pyfiji"])
def test_doctor_and_info_use_canonical_extra_names(tmp_path, capsys, monkeypatch, prog):
    from pyfiji.ext import doctor

    monkeypatch.setattr(doctor, "_backend_available", lambda ext, module: False)
    macro = tmp_path / "vendor.ijm"
    macro.write_text('open("cell.nd2");\n', encoding="utf-8")
    assert entry.main(["--no-prefs", "--doctor", str(macro)], prog=prog) == 0
    text = capsys.readouterr().out
    assert f"{prog} --doctor:" in text
    assert 'pip install "fijera[formats]"' in text
    assert "pyfiji[formats]" not in text

    assert entry.main(["--no-prefs", "--info"], prog=prog) == 0
    text = capsys.readouterr().out
    assert "Optional formats:" in text
    assert "fijera[formats]" in text
    assert "fijera[lif-gpl]" in text and "GPLv3" in text
    assert "Optional packages (fijera[science] / fijera[fast]):" in text
    assert "pyfiji[" not in text


def test_doctor_cli_json_in_process(tmp_path, capsys):
    macro = tmp_path / "clean.ijm"
    macro.write_text(CLEAN_MACRO, encoding="utf-8")

    rc = entry.main(["--no-prefs", "--doctor", str(macro), "--json"], prog="fijera")

    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["counts"] == {"supported": 2}
    assert payload["files"][0]["findings"][0]["target"] == "Gaussian Blur..."


def test_doctor_cli_missing_file_exits_1(tmp_path, capsys):
    rc = entry.main(
        ["--no-prefs", "--doctor", str(tmp_path / "nope.ijm")], prog="fijera"
    )

    captured = capsys.readouterr()
    assert rc == 1
    assert captured.out == ""
    assert "fijera: error:" in captured.err


def test_doctor_subprocess_preserves_cold_registry_without_qt_imports(tmp_path):
    macro = tmp_path / "mixed.ijm"
    macro.write_text(MIXED_MACRO + 'open("stack.czi");\n', encoding="utf-8")
    scanner = tmp_path / "scanner.ijm"
    scanner.write_text(SCANNER_MACRO, encoding="utf-8")
    argv = ["--no-prefs", "--doctor", str(macro), str(scanner), "--json"]
    probe = (
        "import sys\n"
        "from pyfiji.ij1 import executer\n"
        "registry = executer.COMMANDS\n"
        "before = dict(registry)\n"
        "assert before and 'Auto Threshold' not in before\n"
        "from pyfiji.__main__ import main\n"
        f"rc = main({argv!r}, prog='fijera')\n"
        "from pyfiji.ext.doctor import BIOFORMATS_COMMANDS\n"
        "assert executer.COMMANDS is registry and registry == before\n"
        "assert not set(BIOFORMATS_COMMANDS).intersection(registry)\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "assert not qt, qt\n"
        "raise SystemExit(rc)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=180,
        env=_worktree_env(),
        cwd=str(REPO_ROOT),
    )

    assert proc.returncode == 0, proc.stderr
    report = json.loads(proc.stdout)
    assert report["errors"] == []
    assert report["ok"] is False
    mixed_report, scanner_report = report["files"]
    assert mixed_report["source"] == str(macro)
    assert _by_line(mixed_report)[4]["target"] == "TrackMate"
    czi = _by_line(mixed_report)[10]
    assert czi["extension"] == ".czi"
    assert czi["status"] in {"supported", "needs_extra"}
    assert scanner_report["source"] == str(scanner)
    assert scanner_report["ok"] is False
    expected_counts = {
        "bioformats_plugin": 2, "fiji_jar_plugin": 1, "unrecognized": 1,
        "supported": 4, "dynamic": 3,
    }
    expected_counts[czi["status"]] = expected_counts.get(czi["status"], 0) + 1
    assert report["counts"] == expected_counts
    assert [f["line"] for f in scanner_report["findings"]] == [8, 10, 11, 12, 13, 14]


@pytest.mark.parametrize("zarr_present", [False, True])
@pytest.mark.parametrize("name", ["store.ome.zarr", "store.zarr", "STORE.OME.ZARR"])
def test_doctor_zarr_is_natively_supported_with_or_without_the_zarr_package(
    monkeypatch, name, zarr_present
):
    from pyfiji.ext import doctor

    monkeypatch.setattr(doctor, "_backend_available", lambda ext, module: zarr_present)
    report = doctor.check_macro_text(f'open("{name}");')

    (row,) = report["findings"]
    assert row["status"] == "supported"
    assert "built-in pure-Python OME-Zarr" in row["message"]
    assert "needs_extra" not in report["counts"]
    assert report["ok"] is True


def test_doctor_vendor_formats_still_need_their_extra(monkeypatch):
    from pyfiji.ext import doctor

    monkeypatch.setattr(doctor, "_backend_available", lambda ext, module: False)
    report = doctor.check_macro_text('open("a.nd2");\nopen("b.lif");\nopen("c.czi");\n')

    assert report["counts"] == {"needs_extra": 3}
    assert report["ok"] is False
    nd2, lif, czi = report["findings"]
    assert "fijera[formats]" in nd2["message"] and "fijera[formats]" in czi["message"]
    assert "fijera[lif-gpl]" in lif["message"] and "GPLv3" in lif["message"]
    assert "fijera[formats]" not in lif["message"]


@pytest.mark.parametrize("command", ["Read slide.LIF", "Missing readlif"])
def test_batch_lif_diagnostic_names_gpl_opt_in(tmp_path, capsys, command):
    macro = tmp_path / "lif.ijm"
    macro.write_text(f'run("{command}");\n', encoding="utf-8")
    rc = entry.main(["--no-prefs", "--quiet", "--strict", "--batch", str(macro)])
    assert rc == 1
    err = capsys.readouterr().err
    assert 'pip install "fijera[lif-gpl]"' in err and "GPLv3" in err
    assert "fijera[formats]" not in err


@pytest.mark.parametrize(
    "argv, flags",
    [
        (["--pattern", "*.npy"], "--pattern"),
        (["--pat", "*.npy"], "--pattern"),
        (["--recursive"], "--recursive"),
        (["--out-dir", "x"], "--out-dir"),
        (["--virtual"], "--virtual"),
        (["--fail-fast"], "--fail-fast"),
        (["--resume"], "--resume"),
        (["--output-format", "tiff"], "--output-format"),
        (["--out-format", "tiff"], "--output-format"),
        (["--pyramid-levels", "1"], "--pyramid-levels"),
        (["--pyr", "1"], "--pyramid-levels"),
        (["--zarr-format", "2"], "--zarr-format"),
        (["--downsample-mode", "mean"], "--downsample-mode"),
        (["--eval", "1;", "--recursive", "--virtual"], "--recursive, --virtual"),
    ],
)
def test_batch_folder_options_are_rejected_without_batch_folder(argv, flags, capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--no-prefs", *argv])

    assert exc.value.code == 2
    assert f"{flags} requires --batch-folder" in capsys.readouterr().err


@pytest.mark.parametrize("flag", [["--report", "r.json"], ["--dry-run"]])
def test_report_and_dry_run_need_batch_folder_or_pipeline(flag, capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--no-prefs", "--eval", "1;", *flag])

    assert exc.value.code == 2
    assert f"{flag[0]} requires --batch-folder or --pipeline" in capsys.readouterr().err


@pytest.mark.parametrize("diag", [["--info"], ["--list-plugins"], ["--doctor", "m.ijm"]])
@pytest.mark.parametrize(
    "execution",
    [["--eval", "1;"], ["--run", "Invert"], ["--macro", "m.ijm"], ["--batch", "m.ijm"],
     ["--pipeline", "p.json"], ["--batch-folder", ".", "--eval", "1;"]],
)
def test_diagnostics_cannot_combine_with_execution_modes(diag, execution, capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--no-prefs", *diag, *execution])

    assert exc.value.code == 2
    assert "cannot be combined with" in capsys.readouterr().err


def test_inspect_cannot_combine_with_execution_modes(capsys):
    with pytest.raises(SystemExit) as exc:
        entry.main(["--no-prefs", "--inspect", "x.tif", "--eval", "1;"])

    assert exc.value.code == 2
    assert "--inspect cannot be combined with --eval" in capsys.readouterr().err


def test_valid_flag_combinations_still_parse(tmp_path, capsys):
    macro = tmp_path / "clean.ijm"
    macro.write_text(CLEAN_MACRO, encoding="utf-8")

    # Diagnostics keep their companions: --json, --no-prefs, --ijpath, --qc-report.
    assert entry.main(["--no-prefs", "--ijpath", str(tmp_path), "--info", "--json"]) == 0
    json.loads(capsys.readouterr().out)
    assert entry.main(["--no-prefs", "--doctor", str(macro), "--json"]) == 0
    capsys.readouterr()


def test_batch_folder_defaults_resolve_when_flags_are_omitted(monkeypatch, tmp_path):
    import pyfiji.ext.batch as batch

    seen = {}

    def fake_run_batch_folder(folder, **kwargs):
        seen.update(kwargs)
        return {"failed": 0, "files": [], "succeeded": 0, "total": 0}

    monkeypatch.setattr(batch, "run_batch_folder", fake_run_batch_folder)
    monkeypatch.setattr(batch, "format_batch_text", lambda summary: "ok")

    assert entry.main(["--no-prefs", "--batch-folder", str(tmp_path), "--eval", "1;"]) == 0
    assert seen["pattern"] == "*.tif*"
    assert seen["pyramid_levels"] == 1
    assert seen["zarr_format"] == 2
    assert seen["downsample_mode"] == "mean"

    seen.clear()
    argv = [
        "--no-prefs", "--batch-folder", str(tmp_path), "--output-format", "ome-zarr",
        "--pattern", "*.npy", "--pyramid-levels", "3", "--zarr-format", "3",
        "--downsample-mode", "max", "--dry-run",
    ]
    assert entry.main(argv) == 0
    assert seen["pattern"] == "*.npy"
    assert seen["pyramid_levels"] == 3
    assert seen["zarr_format"] == 3
    assert seen["downsample_mode"] == "max"
    assert seen["dry_run"] is True


@pytest.mark.parametrize("exc_type", [RuntimeError, OSError, FileNotFoundError, ValueError])
def test_batch_folder_and_pipeline_normalise_expected_domain_errors(
    monkeypatch, tmp_path, capsys, exc_type
):
    import pyfiji.ext.batch as batch
    import pyfiji.ext.pipeline as pipeline

    def boom(*args, **kwargs):
        raise exc_type("domain failure")

    monkeypatch.setattr(batch, "run_batch_folder", boom)
    monkeypatch.setattr(pipeline, "run_pipeline", boom)

    rc = entry.main(["--no-prefs", "--batch-folder", str(tmp_path), "--eval", "1;"], prog="fijera")
    assert rc == 1
    assert "fijera: error: domain failure" in capsys.readouterr().err

    rc = entry.main(["--no-prefs", "--pipeline", str(tmp_path / "p.json")], prog="fijera")
    assert rc == 1
    assert "fijera: error: domain failure" in capsys.readouterr().err


@pytest.mark.parametrize("exc_type", [TypeError, KeyError, AttributeError])
def test_batch_folder_and_pipeline_do_not_swallow_programmer_errors(
    monkeypatch, tmp_path, exc_type
):
    import pyfiji.ext.batch as batch
    import pyfiji.ext.pipeline as pipeline

    def boom(*args, **kwargs):
        raise exc_type("bug")

    monkeypatch.setattr(batch, "run_batch_folder", boom)
    monkeypatch.setattr(pipeline, "run_pipeline", boom)

    with pytest.raises(exc_type):
        entry.main(["--no-prefs", "--batch-folder", str(tmp_path), "--eval", "1;"])
    with pytest.raises(exc_type):
        entry.main(["--no-prefs", "--pipeline", str(tmp_path / "p.json")])
