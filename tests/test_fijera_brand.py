"""Public Fijera brand, `fijera` alias namespace, CLI, entry points, and metadata checks."""
from __future__ import annotations

import importlib
import importlib.metadata
import json
import pathlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _subprocess_env() -> dict[str, str]:
    import os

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


_POOLED: dict[str, object] = {}


def _import_probe(module_name: str) -> str:
    return (
        "import importlib, sys\n"
        f"importlib.import_module({module_name!r})\n"
        "qt = sorted(m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.'))\n"
        "assert qt == [], qt\n"
    )


def _cli_probe(argv: list[str]) -> str:
    return (
        "import sys\n"
        "from fijera.__main__ import main\n"
        "try:\n"
        f"    rc = main({argv!r})\n"
        "except SystemExit as exc:\n"
        "    rc = exc.code\n"
        "assert rc == 0, rc\n"
        "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]\n"
        "assert qt == [], qt\n"
    )


def _probe_for(item) -> str | None:
    if item.originalname == "test_fijera_display_free_imports_never_load_pyside6":
        return _import_probe(item.callspec.params["module_name"])
    if item.originalname == "test_fijera_cli_headless_flags_and_zero_pyside6":
        return _cli_probe(item.callspec.params["argv"])
    return None


def _run_probe(probe: str):
    try:
        return subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO_ROOT),
            env=_subprocess_env(),
            capture_output=True,
            text=True,
            timeout=30,
        )
    except Exception as exc:  # re-raised in the owning test
        return exc


def _pooled_probe(request):
    """Run this module's *selected* subprocess probes concurrently, once; `-k` runs only its own."""
    if not _POOLED:
        jobs = {
            it.nodeid: probe
            for it in request.session.items
            if it.module is request.module and (probe := _probe_for(it)) is not None
        }
        with ThreadPoolExecutor(max_workers=4) as pool:
            _POOLED.update(zip(jobs, pool.map(_run_probe, jobs.values()), strict=True))
    result = _POOLED[request.node.nodeid]
    if isinstance(result, Exception):
        raise result
    return result


def test_fijera_alias_identity_and_live_mutation_roundtrip():
    import fijera
    import fijera.api
    import fijera.ext.deconvolution
    import fijera.ij1
    import fijera.ij1.macro as fijera_macro
    import pyfiji
    import pyfiji.api
    from pyfiji.ij1 import macro as pyfiji_macro

    assert fijera.__version__ == pyfiji.__version__ == "0.7.0"
    assert fijera.api.open_image is pyfiji.api.open_image
    assert fijera.ext.deconvolution.gaussian_psf is not None
    assert pyfiji.api.__name__ == "pyfiji.api"
    assert fijera.api.__name__ == "fijera.api"
    assert type(sys.modules["fijera.ij1.macro"]).__name__ == "_AliasModule"
    assert object.__getattribute__(sys.modules["fijera.ij1.macro"], "_target") is sys.modules["pyfiji.ij1.macro"]
    assert pyfiji.ij1.macro is sys.modules["pyfiji.ij1.macro"]

    # Live attribute mutation & options propagate cleanly across fijera.ij1.macro <-> pyfiji.ij1.macro
    orig = pyfiji_macro.batch_mode
    orig_opts = pyfiji_macro.get_options()
    try:
        fijera_macro.batch_mode = not orig
        assert pyfiji_macro.batch_mode is (not orig)
        pyfiji_macro.batch_mode = orig
        assert fijera_macro.batch_mode is orig
        fijera_macro.set_options("x=1")
        assert sys.modules["pyfiji.ij1.macro"].get_options() == "x=1 "
    finally:
        pyfiji_macro.batch_mode = orig
        fijera_macro.set_options(orig_opts)

    # `from fijera.api import *` exposes public API symbols cleanly
    ns: dict[str, object] = {}
    exec("from fijera.api import *", ns)
    assert "open_image" in ns and "to_numpy" in ns

    # Submodule roundtrip via fijera.api functions works identically
    imp = fijera.api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="fijera_probe")
    assert np.shares_memory(fijera.api.to_numpy(imp), pyfiji.api.to_numpy(imp))

    with pytest.raises(ModuleNotFoundError):
        importlib.import_module("fijera.nonexistent_submodule_xyz")
    with pytest.raises(AttributeError):
        _ = fijera.nonexistent_root_xyz


@pytest.mark.parametrize(
    "module_name",
    ["fijera", "fijera.api", "fijera.bench_core", "fijera.ext", "fijera.ext.colocalization", "fijera.ij1"],
)
def test_fijera_display_free_imports_never_load_pyside6(module_name: str, request):
    proc = _pooled_probe(request)
    assert proc.returncode == 0, f"{module_name}: stdout={proc.stdout!r} stderr={proc.stderr!r}"


@pytest.mark.parametrize(
    "argv",
    [
        ["--version"],
        ["--info"],
        ["--info", "--json"],
        ["--list-plugins"],
        ["--no-prefs", "--batch", "--eval", "print(1+2);"],
    ],
)
def test_fijera_cli_headless_flags_and_zero_pyside6(argv: list[str], request):
    proc = _pooled_probe(request)
    assert proc.returncode == 0, f"argv={argv!r} stdout={proc.stdout!r} stderr={proc.stderr!r}"
    if argv == ["--version"]:
        assert proc.stdout.strip() == "Fijera 0.7.0"
    elif argv == ["--info"]:
        assert "Fijera 0.7.0" in proc.stdout
        assert "fijera.plugins" in proc.stdout
    elif argv == ["--info", "--json"]:
        data = json.loads(proc.stdout)
        assert data["fijera_version"] == "0.7.0"
        assert data["pyfiji_version"] == "0.7.0"
    elif argv == ["--list-plugins"]:
        assert "fijera.plugins" in proc.stdout
    elif "--eval" in argv:
        assert proc.stdout.strip() == "3"


def test_fijera_plugins_entry_point_group_discovery_and_bare_invented_zero(monkeypatch):
    from pyfiji.ext import entry_points
    from pyfiji.ij1 import executer, menus

    menus.reset_menu_bar()
    menus.menu_bar()
    saved_commands = dict(executer.COMMANDS)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)

    seen_calls: list[str] = []
    fake_ep = SimpleNamespace(
        name="fijera_demo_plugin",
        value="fijera_demo_plugin:run",
        group="fijera.plugins",
        load=lambda: {
            "menu": "Plugins>FijeraExt",
            "label": "Fijera Smoke Action",
            "command": lambda arg: seen_calls.append(arg),
            "arg": "ok",
        },
    )

    class _FakeEntryPoints:
        def select(self, *, group=None):
            return [fake_ep] if group == "fijera.plugins" else []

    try:
        # Bare install without entry points installs 0 rows
        assert entry_points.install(menus, entry_points_provider=lambda _g: []) == []

        monkeypatch.setattr(importlib.metadata, "entry_points", lambda: _FakeEntryPoints())
        discovered = entry_points.discover()
        assert [ep.name for ep in discovered] == ["fijera_demo_plugin"]

        added = entry_points.install(menus)
        assert added == ["Fijera Smoke Action"]
        executer.run("Fijera Smoke Action")
        assert seen_calls == ["ok"]
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        menus.reset_menu_bar()


def test_fijera_brand_metadata_and_wordmarks_lf():
    checks = (
        ("packaging/conda-recipe/meta.yaml", ('{% set name = "fijera" %}', '{% set version = "0.7.0" %}', "Fijera")),
        ("CITATION.cff", ('title: "Fijera"', "Fijera")),
        ("docs/images/logo-wordmark-light.svg", ('<title id="title">Fijera</title>', ">Fijera</text>")),
        ("docs/images/logo-wordmark-dark.svg", ('<title id="title">Fijera</title>', ">Fijera</text>")),
        (
            "docs/adr/0025-fijera-namespace-and-package-layout.md",
            ("fijera", "_ALLOWED_ROOTS", "src/pyfiji/", "fijera.__all__"),
        ),
        (
            "docs/adr/0005-fiji-window-target.md",
            ('WINDOW_TITLE = "Fijera"', "0025-fijera-namespace-and-package-layout.md"),
        ),
    )
    for rel, tokens in checks:
        path = REPO_ROOT / rel
        assert path.is_file(), f"missing {rel}"
        raw = path.read_bytes()
        assert b"\r\n" not in raw, f"{rel} must use LF line endings"
        text = raw.decode("utf-8")
        for tok in tokens:
            assert tok in text, f"{rel} missing {tok!r}"


def test_fijera_selective_proxy_policy_and_display_free_all():
    """ADR 0025: 8 public roots are proxied; 6 internal Fiji-measurement/raster roots stay internal."""
    import fijera
    from fijera import _alias

    assert fijera.__all__ == ["__version__", "api", "ext", "ij1"]
    assert _alias._ALLOWED_ROOTS == frozenset(
        {"api", "ext", "ij1", "ui", "plugins", "painter", "demo", "bench_core"}
    )
    for internal in (
        "fiji_bridge",
        "fiji_hooks",
        "fiji_menubar",
        "fiji_status_bar",
        "fiji_toolset",
        "raster_painter",
    ):
        with pytest.raises(ModuleNotFoundError):
            importlib.import_module(f"fijera.{internal}")


def test_fijera_tier1_runtime_aliases_provenance_qc_and_logs(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """Verify Tier 1 Fijera aliases, provenance keys, QC defaults, BIDS sidecar, and log prefixes."""
    import fijera
    import ij as ij_compat
    from fijera import api, plugins as dir_plugins
    from fijera.ext import (
        batch,
        doctor,
        entry_points,
        pipeline,
        reporting,
        reproducibility,
        scripting,
    )
    from fijera.ij1 import about_box, drag_and_drop, executer, imagej, macro_runner
    from fijera.ij1.ij import IJ
    from fijera.ij1.shortfall import NotTranscribed

    saved_logs = list(IJ.logs)
    try:
        # 1. Version / AboutBox identity strings
        assert imagej.version().startswith(f"Fijera {fijera.__version__}/")
        about_lines = about_box.current_text()
        assert about_lines[0].startswith(f"Fijera {fijera.__version__}/")
        assert about_lines[6] == "ImageJ is in the public domain"

        # 2. register_python_extensions exposes Fijera/fijera alongside PyFiji/pyfiji + doctor accepts them
        try:
            api.register_python_extensions({"double": lambda x: float(x) * 2.0})
            for alias in ("Fijera", "fijera", "PyFiji", "pyfiji"):
                res = api.run_macro(
                    f'Ext.install("{alias}"); out = Ext.double(3.5); return "" + out;'
                )
                assert res["return_value"] == "7.0", (alias, res)
                report = doctor.check_macro_text(f'Ext.install("{alias}");\n')
                assert report["ok"] is True, (alias, report)
                assert report["findings"][0]["status"] == "supported"
        finally:
            scripting.unregister_python_extensions()

        # 3. Provenance JSON includes both fijera_version and pyfiji_version, and methods text accepts either
        sinfo = api.session_info()
        assert sinfo["fijera_version"] == sinfo["pyfiji_version"] == fijera.__version__
        fijera_only = {k: v for k, v in sinfo.items() if k != "pyfiji_version"}
        pyfiji_only = {k: v for k, v in sinfo.items() if k != "fijera_version"}
        with monkeypatch.context() as mp:
            mp.setattr(reproducibility, "session_info", lambda **_kw: fijera_only)
            assert f"Fijera (version {fijera.__version__}" in reproducibility.generate_methods_text()
            mp.setattr(reproducibility, "session_info", lambda **_kw: pyfiji_only)
            assert f"Fijera (version {fijera.__version__}" in reproducibility.generate_methods_text()

        saved_steps = dict(pipeline._CUSTOM_STEPS)
        try:
            pipeline.register_step("brand_noop", lambda value=1: value)
            pres = pipeline.run_pipeline({"steps": [{"id": "s1", "op": "brand_noop"}]})
            assert pres.provenance["fijera_version"] == pres.provenance["pyfiji_version"] == fijera.__version__
            # Pipeline export_qc_report step defaults to "Fijera QC Report - <name>"
            pipe_qc = tmp_path / "pipe_qc.html"
            arr = np.zeros((8, 8), dtype=np.uint8)
            pipeline.register_step("brand_img", lambda: arr)
            pipeline.run_pipeline(
                {
                    "name": "brand_pipe",
                    "steps": [
                        {"id": "img", "op": "brand_img"},
                        {"id": "qc", "op": "export_qc_report", "inputs": "img", "params": {"path": str(pipe_qc)}},
                    ],
                }
            )
            assert "<h1>Fijera QC Report - brand_pipe</h1>" in pipe_qc.read_text(encoding="utf-8")
        finally:
            pipeline._CUSTOM_STEPS.clear()
            pipeline._CUSTOM_STEPS.update(saved_steps)

        # 4. QC report default title, batch QC title, HTML subtitle, and BIDS Software (normal + empty fallback)
        qc_out = api.export_qc_report([("img", arr)], tmp_path / "qc.html", include_bids_json=True)
        qc_html = qc_out.read_text(encoding="utf-8")
        assert "<h1>Fijera QC Report</h1>" in qc_html
        assert f"Generated by Fijera {fijera.__version__}" in qc_html
        bids = json.loads(qc_out.with_suffix(".bids.json").read_text(encoding="utf-8"))
        assert bids["Software"] == "Fijera"

        empty_qc = reporting.export_qc_report([], tmp_path / "empty_qc.html", include_bids_json=True)
        empty_bids = json.loads(empty_qc.with_suffix(".bids.json").read_text(encoding="utf-8"))
        assert empty_bids["Software"] == "Fijera"
        assert empty_bids["Title"] == "Fijera QC Report"

        batch_in = tmp_path / "batch_sample"
        batch_in.mkdir()
        api.save_ome_tiff(api.from_numpy(arr, title="a.tif"), batch_in / "a.ome.tif")
        batch_qc = tmp_path / "batch_qc.html"
        batch.run_batch_folder(batch_in, pattern="*.tif*", eval_code="x = 1;", qc_report_path=batch_qc)
        assert "<h1>Fijera Batch QC Report - batch_sample</h1>" in batch_qc.read_text(encoding="utf-8")

        # 5. ij.ImagePlus invalid-argument TypeError names Fijera ImagePlus, and Macro_Runner uses <fijera-script>
        with pytest.raises(TypeError, match=r"\(Fijera ImagePlus\)"):
            ij_compat.ImagePlus(12345)
        monkeypatch.setattr(macro_runner.Macro_Runner, "file_path", None)
        assert macro_runner.Macro_Runner.run_python("result = __file__") == "<fijera-script>"

        # 6. <<Fijera: ...>> diagnostic log prefixes across executer (all 3 arms), plugins, entry_points, and DnD
        IJ.logs.clear()
        executer.report_shortfall("Synthetic Missing", NotTranscribed("missing method"))
        assert any(line.startswith("<<Fijera: Synthetic Missing is not transcribed") for line in IJ.logs)

        no_faithful_cmd = next(
            (k for k, v in executer.COMMANDS.items() if v[0] is executer.NoFaithfulForm),
            None,
        )
        assert no_faithful_cmd is not None
        IJ.logs.clear()
        executer.report_shortfall(no_faithful_cmd, NotTranscribed("ruled out"))
        assert any(line.startswith(f"<<Fijera: {no_faithful_cmd} —") for line in IJ.logs)

        IJ.logs.clear()
        executer.report_shortfall("Invert", NotTranscribed("inner arm"))
        assert any(line.startswith("<<Fijera: Invert reached something not transcribed") for line in IJ.logs)

        IJ.logs.clear()
        fake_plugins_dir = tmp_path / "plugins_probe"
        fake_plugins_dir.mkdir()
        (fake_plugins_dir / "pyfiji.config").write_text('"Top", m.C\n', encoding="utf-8")
        dir_plugins.discover(SimpleNamespace(plugins_path=lambda: str(fake_plugins_dir)))
        assert any(line.startswith("<<Fijera: pyfiji.config directly in plugins/") for line in IJ.logs)

        def _boom():
            raise RuntimeError("boom")

        IJ.logs.clear()
        bad_ep = SimpleNamespace(name="bad_ep", value="bad:ep", load=_boom)
        entry_points.install(None, entry_points_provider=[bad_ep])
        assert any(line.startswith("<<Fijera: entry point 'bad_ep' failed to load:") for line in IJ.logs)

        def _raise_url(_u):
            raise NotTranscribed("url arm")

        IJ.logs.clear()
        dnd = drag_and_drop.DragAndDrop()
        monkeypatch.setattr(dnd, "open_url", _raise_url)
        dnd.open_dropped(["https://example.invalid/sample.tif"])
        assert any(line.startswith("<<Fijera: ") for line in IJ.logs)

        # 7. Doctor user-facing messages cite fijera.ext.* rather than pyfiji.ext.*
        ext_report = doctor.check_macro_text('run("Auto Threshold", "method=Otsu");\n')
        assert "fijera.ext.install()" in ext_report["findings"][0]["message"]
        assert "pyfiji.ext.install()" not in ext_report["findings"][0]["message"]

        monkeypatch.setattr(doctor, "_backend_available", lambda _ext, _mod: True)
        vendor_status, vendor_msg = doctor._classify_extension(".nd2", "/tmp/x.nd2")
        assert vendor_status == "supported" and "fijera.ext.readers" in vendor_msg
        reg_status, reg_msg = doctor._classify_extension(".custom_probe", "/tmp/x.custom_probe")
        assert reg_status == "supported" and "fijera.ext.readers" in reg_msg
    finally:
        IJ.logs[:] = saved_logs
