"""Integration tests for Wave 4 (M4A): CLI wiring and `pyfiji.api` / `fijera.api` exports across Tiers 1-3."""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import pathlib
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import __main__ as cli, api, ext
from pyfiji.ij1 import analyzer
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi


def _write_test_tiff(path: pathlib.Path, shape: tuple[int, ...] = (32, 32), val: int = 10) -> pathlib.Path:
    arr = np.full(shape, val, dtype=np.uint16)
    arr[4:12, 4:12] = val + 50
    tifffile.imwrite(path, arr)
    return path


# ---------------------------------------------------------------------------
# Public API exports & display installation
# ---------------------------------------------------------------------------


def test_api_all_exports_present_and_display_free() -> None:
    expected_new = {
        "run_macro",
        "to_dask",
        "list_scenes",
        "open_ome_zarr_plate",
        "save_ome_zarr_plate",
        "record_provenance",
        "show_notebook",
        "debug_macro",
        "load_rois",
        "save_rois",
        "rois_to_geojson",
        "geojson_to_rois",
        "labels_to_geojson",
        "save_ome_zarr_labels",
        "open_ome_zarr_labels",
        "load_cellpose_seg",
        "relate_objects",
        "assign_spots_to_cells",
        "colocalize_by_label",
        "object_colocalize",
        "ripley_k_cross",
        "measure_objects",
        "to_anndata",
        "parse_plate_metadata",
        "summarize_replicates",
        "z_prime_factor",
        "ssmd",
        "compare_conditions",
        "fit_dose_response_4pl",
        "build_plate_heatmap_svg",
        "OpticalQCResult",
        "estimate_psf_from_beads",
        "calibrate_chromatic_shift",
        "apply_chromatic_correction",
        "register_volume_timelapse",
        "deconvolve_hyperstack",
        "correct_z_attenuation",
        "compute_msd",
        "export_trackmate_xml",
        "export_tracks_csv",
        "tracks_to_results_table",
        "fit_msd",
        "classify_track_motion",
        "import_trackmate_xml",
        "tracks_to_rois",
        "render_tracks_rgb",
    }
    import fijera.api as fapi

    for name in expected_new:
        assert name in api.__all__, f"Missing {name} from pyfiji.api.__all__"
        assert hasattr(api, name), f"Missing api.{name}"
        assert hasattr(fapi, name), f"Missing fijera.api.{name}"

    # Verify zero Qt/PySide6 imports in an isolated subprocess
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, pyfiji.api, fijera.api, pyfiji.ext; "
                "res = pyfiji.ext.install(); "
                "assert isinstance(res, list) and all(not r.get('invented') for r in res); "
                "qt = [m for m in sys.modules if m == 'PySide6' or m.startswith('PySide6.')]; "
                "assert not qt, f'Qt imported: {qt}'"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    imp = api.from_numpy(np.arange(64, dtype=np.uint8).reshape(8, 8), title="repr_check")
    assert hasattr(imp, "_repr_html_") and callable(imp._repr_html_)
    assert hasattr(imp, "_repr_png_") and callable(imp._repr_png_)
    html = imp._repr_html_()
    assert isinstance(html, str) and "<img" in html

    res = ext.install()
    assert isinstance(res, list) and all(not r.get("invented") for r in res)


def test_api_run_macro_and_debug_macro() -> None:
    res = api.run_macro('print("hello_macro"); return "done";')
    assert res["return_value"] == "done"
    assert "hello_macro" in res["logs"]
    assert res["error"] is None

    with pytest.raises(RuntimeError):
        api.run_macro('exit("stop_here");', strict=True)

    non_strict = api.run_macro('exit("soft_stop");', strict=False)
    assert non_strict["error"] is not None

    dbg = api.debug_macro(
        "a = 2;\nb = a + 3;\nc = b * 2;",
        breakpoints=[2],
        watch=["a", "c"],
    )
    assert dbg["ok"] is True
    assert 2 in dbg["lines_visited"]
    assert len(dbg["events"]) >= 2


def test_api_lazy_dask_xarray_napari_and_remote_zarr(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> None:
    tiff_path = tmp_path / "stack.tif"
    vol = np.arange(8 * 16 * 16, dtype=np.uint16).reshape(8, 16, 16)
    tifffile.imwrite(tiff_path, vol)

    imp_v = api.open_image(tiff_path, virtual=True)
    try:
        if importlib.util.find_spec("dask") is None:
            with pytest.raises(ImportError, match="dask"):
                api.to_dask(imp_v)

        # Lightweight lazy dask stub verifies 0 planes eagerly read through virtual stack
        class _LazyBlock:
            def __init__(self, shape: tuple[int, ...], dtype: np.dtype[Any]):
                self.shape = tuple(shape)
                self.ndim = len(self.shape)
                self.dtype = dtype

            def __getitem__(self, item: Any) -> _LazyBlock:
                if not isinstance(item, tuple):
                    item = (item,)
                new_shape = [
                    dim for idx, dim in zip(item, self.shape, strict=False) if not isinstance(idx, int)
                ]
                new_shape.extend(self.shape[len(item) :])
                return _LazyBlock(tuple(new_shape), self.dtype)

        dask_stub = types.ModuleType("dask")
        dask_stub.delayed = lambda fn: (lambda *a, **kw: (fn, a, kw))  # type: ignore[attr-defined]
        da_stub = types.ModuleType("dask.array")
        da_stub.from_delayed = lambda _d, shape, dtype: _LazyBlock(shape, np.dtype(dtype))  # type: ignore[attr-defined]
        da_stub.from_array = lambda arr, chunks="auto": _LazyBlock(arr.shape, arr.dtype)  # type: ignore[attr-defined]

        def _stack(items: list[_LazyBlock], axis: int = 0) -> _LazyBlock:
            first = items[0]
            shape = list(first.shape)
            shape.insert(axis, len(items))
            return _LazyBlock(tuple(shape), first.dtype)

        da_stub.stack = _stack  # type: ignore[attr-defined]
        dask_stub.array = da_stub  # type: ignore[attr-defined]
        monkeypatch.setitem(sys.modules, "dask", dask_stub)
        monkeypatch.setitem(sys.modules, "dask.array", da_stub)

        physical_reads: list[int] = []
        orig_read = imp_v.planes._read_physical_page

        def _counting_read(idx: int):
            physical_reads.append(idx)
            return orig_read(idx)

        monkeypatch.setattr(imp_v.planes, "_read_physical_page", _counting_read)

        da = api.to_dask(imp_v, chunks=(1, 16, 16))
        assert tuple(da.shape) == (1, 8, 1, 16, 16)
        assert physical_reads == []

        layer_data, layer_meta, layer_type = api.to_napari_layer(imp_v, layer_type="image", lazy=True)
        assert layer_type == "image"
        assert tuple(layer_data.shape) == (8, 16, 16)
        assert "scale" in layer_meta
        assert physical_reads == []
    finally:
        imp_v.close()

    # Multi-type Napari round-trip (labels + shapes)
    labels = np.array([[0, 1], [2, 2]], dtype=np.int32)
    ldata, lmeta, ltype = api.to_napari_layer(labels, layer_type="labels", name="seg")
    assert ltype == "labels"
    back_labels = api.from_napari_layer(ldata, lmeta, layer_type="labels")
    assert np.array_equal(back_labels, labels)

    roi = Roi(2, 3, 10, 12)
    sdata, smeta, stype = api.to_napari_layer([roi], layer_type="shapes")
    assert stype == "shapes"
    back_rois = api.from_napari_layer(sdata, smeta, layer_type="shapes")
    assert len(back_rois) == 1

    # Remote OME-Zarr URL must route to readers.open_zarr and NEVER IJ1 opener.open_url
    called: list[tuple[str, int]] = []
    from pyfiji.ext import readers

    def _fake_open_zarr(url: str, *, level: int = 0, **kwargs):
        called.append((str(url), int(level)))
        return api.from_numpy(np.zeros((8, 8), dtype=np.uint8), title="remote")

    monkeypatch.setattr(readers, "open_zarr", _fake_open_zarr)
    imp_remote = api.open_image("https://example.org/sample.ome.zarr", virtual=False, level=1)
    assert called == [("https://example.org/sample.ome.zarr", 1)]
    assert imp_remote.title == "remote"


def test_api_annotations_single_cell_assay_optics_tracking_provenance(tmp_path: pathlib.Path) -> None:
    # Annotations & OME-Zarr labels
    rois = [Roi(1, 2, 5, 6), Roi(10, 12, 6, 8, type=1)]
    zip_path = api.save_rois(rois, tmp_path / "rois.zip")
    assert len(api.load_rois(zip_path)) == 2
    gj = api.rois_to_geojson(rois)
    assert len(api.geojson_to_rois(gj)) == 2

    labels = np.zeros((24, 24), dtype=np.int32)
    labels[2:8, 2:8] = 1
    labels[14:20, 14:20] = 2
    assert len(api.labels_to_geojson(labels)["features"]) == 2
    zarr_lbl = api.save_ome_zarr_labels(labels, tmp_path / "lbl.ome.zarr", name="cells")
    loaded_lbl, _ = api.open_ome_zarr_labels(zarr_lbl, name="cells")
    assert np.array_equal(loaded_lbl, labels)

    # Single-cell + provenance
    img = np.zeros((24, 24), dtype=np.float32)
    img[2:8, 2:8] = 100.0
    img[14:20, 14:20] = 200.0
    report_p = tmp_path / "prov.json"
    methods_p = tmp_path / "methods.md"
    with api.record_provenance("Tier2 Run", report_path=report_p, methods_path=methods_p):
        objs = api.measure_objects(img, labels, measure_neighbors=True)
        assert len(objs) == 2
        rel = api.relate_objects(labels, labels)
        assert rel["child_to_parent"] == {1: 1, 2: 2}
    assert report_p.is_file() and methods_p.is_file()
    assert "measure_objects" in methods_p.read_text(encoding="utf-8")

    # Assay QC + plate heatmap
    zp = api.z_prime_factor([100.0, 102.0, 99.0], [10.0, 11.0, 9.5])
    assert zp > 0.5
    s = api.ssmd([100.0, 102.0, 99.0], [10.0, 11.0, 9.5])
    assert s > 5.0
    dr = api.fit_dose_response_4pl([0.01, 0.1, 1.0, 10.0, 100.0], [0.05, 0.15, 0.5, 0.85, 0.95])
    assert 0.1 < dr["ec50"] < 10.0
    svg = api.build_plate_heatmap_svg({"A01": 1.0, "B02": 0.5})
    assert "<svg" in svg

    # Optics + Tracking
    bead_img = np.zeros((25, 25), dtype=np.float32)
    yy, xx = np.mgrid[0:25, 0:25]
    bead_img += 1000.0 * np.exp(-((yy - 12.0) ** 2 + (xx - 12.0) ** 2) / (2 * 1.4**2))
    psf_res = api.estimate_psf_from_beads(bead_img, pixel_size_um=0.1)
    assert isinstance(psf_res, api.OpticalQCResult)
    assert psf_res.fwhm_xy is not None and all(v > 0 for v in psf_res.fwhm_xy)

    t_stack = np.zeros((4, 32, 32), dtype=np.float32)
    for t in range(4):
        yy2, xx2 = np.mgrid[0:32, 0:32]
        t_stack[t] = 500.0 * np.exp(-((yy2 - 16.0) ** 2 + (xx2 - (8.0 + 3.0 * t)) ** 2) / (2 * 1.2**2))
    tracks = api.track_spots(t_stack, radius=1.5, threshold=20.0, max_distance=6.0, min_track_length=3)
    assert len(tracks) >= 1
    xml_out = api.export_trackmate_xml(tracks, tmp_path / "tracks.xml")
    reimported, _ = api.import_trackmate_xml(xml_out)
    assert len(reimported) == len(tracks)
    csv_out = api.export_tracks_csv(tracks, tmp_path / "tracks.csv")
    assert csv_out.is_file()
    assert len(api.tracks_to_rois(tracks)) == len(tracks)
    rgb = api.render_tracks_rgb(t_stack[0], tracks)
    assert rgb.shape == (32, 32, 3)

    # OME-Zarr HCS plate round-trip + list_scenes + show_notebook
    well_a = api.from_numpy(np.full((16, 16), 5, dtype=np.uint8), title="A1")
    plate_dir = api.save_ome_zarr_plate({"A/1": well_a}, tmp_path / "plate.ome.zarr")
    loaded_plate = api.open_ome_zarr_plate(plate_dir)
    assert isinstance(loaded_plate, dict) and ("A/1/0" in loaded_plate or len(loaded_plate) >= 1)
    scenes = api.list_scenes(tiff_path if (tiff_path := tmp_path / "s.tif").exists() else _write_test_tiff(tiff_path))
    assert len(scenes) >= 1
    rendered = api.show_notebook(well_a)
    assert (isinstance(rendered, str) and "<img" in rendered) or hasattr(rendered, "_repr_html_")


# ---------------------------------------------------------------------------
# CLI flags across Tiers 1-3
# ---------------------------------------------------------------------------


def test_cli_quiet_strict_abort_and_diagnostics(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    macro_exit = tmp_path / "abort.ijm"
    macro_exit.write_text('exit("bad input");\n', encoding="utf-8", newline="\n")

    rc_non_strict = cli.main(["--no-prefs", "--quiet", "--batch", str(macro_exit)], prog="pyfiji")
    cap = capsys.readouterr()
    assert rc_non_strict == 0
    assert "[aborted]" not in cap.out
    assert "<<error>>" not in cap.out
    assert cap.err == "" or "bad input" in cap.err or "aborted" in cap.err

    rc_strict = cli.main(["--no-prefs", "--quiet", "--strict", "--batch", str(macro_exit)], prog="pyfiji")
    cap2 = capsys.readouterr()
    assert rc_strict == 1
    assert "[aborted]" not in cap2.out
    assert "<<error>>" not in cap2.out

    # Typo command -> fuzzy "Did you mean" on stderr
    typo_macro = tmp_path / "typo.ijm"
    typo_macro.write_text('run("Gaussian Blurr...", "sigma=1");\n', encoding="utf-8", newline="\n")
    rc_typo = cli.main(["--no-prefs", "--quiet", "--strict", "--batch", str(typo_macro)], prog="pyfiji")
    cap3 = capsys.readouterr()
    assert rc_typo == 1
    assert "Did you mean:" in cap3.err
    assert "Gaussian Blur" in cap3.err

    # Bio-Formats hint on stderr
    bf_macro = tmp_path / "bf.ijm"
    bf_macro.write_text('run("Bio-Formats Importer", "open=sample.czi");\n', encoding="utf-8", newline="\n")
    rc_bf = cli.main(["--no-prefs", "--quiet", "--strict", "--batch", str(bf_macro)], prog="pyfiji")
    cap4 = capsys.readouterr()
    assert rc_bf == 1
    assert "fijera[formats]" in cap4.err or "rewrite-bioformats" in cap4.err


def test_cli_eval_stdin_results_csv_and_json(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    analyzer.set_results_table(ResultsTable())
    macro = 'newImage("stdin", "8-bit white", 16, 16, 1);\nrun("Measure");\n'
    monkeypatch.setattr(sys, "stdin", io.StringIO(macro))
    csv_out = tmp_path / "single.csv"
    rc = cli.main(
        ["--no-prefs", "--quiet", "--batch", "--eval", "-", "--results-csv", str(csv_out)],
        prog="fijera",
    )
    capsys.readouterr()
    assert rc == 0
    assert csv_out.is_file()
    with csv_out.open("r", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) >= 1

    # `--batch --json` emits valid JSON without raw stdout pollution
    rc_json = cli.main(
        ["--no-prefs", "--quiet", "--batch", "--eval", 'print("hi"); return "ok";', "--json"],
        prog="fijera",
    )
    out = capsys.readouterr().out
    assert rc_json == 0
    payload = json.loads(out)
    assert payload["ok"] is True
    assert payload["return_value"] == "ok"
    assert "hi" in payload["logs"]


def test_cli_batch_py_set_parameters(tmp_path: pathlib.Path, capsys: pytest.CaptureFixture[str]) -> None:
    script = tmp_path / "param_script.py"
    script.write_text(
        "#@ int (value=2) factor\n"
        "#@ output result\n"
        "result = int(factor) * 10\n"
        "print(f'FACTOR_OUT={result}')\n",
        encoding="utf-8",
        newline="\n",
    )
    rc = cli.main(
        ["--no-prefs", "--batch", str(script), "--set", "factor=7"],
        prog="pyfiji",
    )
    out = capsys.readouterr().out
    assert rc == 0
    assert "FACTOR_OUT=70" in out


def test_cli_to_python_check_plugins_init_plugin_and_doctor_rewrite(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    macro = tmp_path / "sample.ijm"
    macro.write_text('run("Gaussian Blur...", "sigma=2");\n', encoding="utf-8", newline="\n")
    py_out = tmp_path / "sample.py"
    rc_tp = cli.main(["--to-python", str(macro), "-o", str(py_out)], prog="pyfiji")
    capsys.readouterr()
    assert rc_tp == 0
    assert py_out.is_file()
    assert "gaussian" in py_out.read_text(encoding="utf-8").lower()

    # --check-plugins --json
    rc_cp = cli.main(["--check-plugins", "--json"], prog="pyfiji")
    cp_out = json.loads(capsys.readouterr().out)
    assert rc_cp == 0
    assert cp_out["ok"] is True

    # --init-plugin
    rc_ip = cli.main(["--init-plugin", "demo_filter", "--dir", str(tmp_path)], prog="pyfiji")
    created_path = pathlib.Path(capsys.readouterr().out.strip())
    assert rc_ip == 0
    assert created_path.is_dir()
    assert (created_path / "pyproject.toml").is_file()

    # --doctor --rewrite-bioformats --in-place
    bf_ijm = tmp_path / "bf_rewrite.ijm"
    bf_ijm.write_text('run("Bio-Formats Importer", "open=/data/stack.ome.tif");\n', encoding="utf-8", newline="\n")
    rc_rw = cli.main(["--doctor", str(bf_ijm), "--rewrite-bioformats", "--in-place"], prog="pyfiji")
    capsys.readouterr()
    assert rc_rw == 0
    assert 'open("/data/stack.ome.tif")' in bf_ijm.read_text(encoding="utf-8")


def test_cli_trace_and_batch_folder_scale_flags(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # --trace --break --watch --trace-json
    trace_ijm = tmp_path / "traced.ijm"
    trace_ijm.write_text("x = 1;\ny = x + 4;\n", encoding="utf-8", newline="\n")
    trace_json = tmp_path / "trace.json"
    rc_tr = cli.main(
        [
            "--no-prefs",
            "--quiet",
            "--batch",
            str(trace_ijm),
            "--trace",
            "--break",
            "2",
            "--watch",
            "x",
            "--watch",
            "y",
            "--trace-json",
            str(trace_json),
        ],
        prog="pyfiji",
    )
    capsys.readouterr()
    assert rc_tr == 0
    tdata = json.loads(trace_json.read_text(encoding="utf-8"))
    assert tdata["ok"] is True
    assert 2 in tdata["lines_visited"]

    # --batch-folder with --pipeline --set --limit --workers --methods --quarep-report
    in_dir = tmp_path / "imgs"
    out_dir = tmp_path / "out"
    in_dir.mkdir()
    for i in range(4):
        _write_test_tiff(in_dir / f"c_{i}.tif")

    pipe_spec = tmp_path / "pipe.json"
    pipe_spec.write_text(
        json.dumps(
            {
                "version": 1,
                "name": "scale_pipe",
                "variables": {"sigma": 1.0},
                "steps": [
                    {"id": "load", "op": "open", "params": {"path": "${input}"}},
                    {
                        "id": "blur",
                        "op": "ij.run",
                        "inputs": {"image": "${load}"},
                        "params": {"command": "Gaussian Blur...", "options": "sigma=${sigma}"},
                    },
                ],
            }
        ),
        encoding="utf-8",
        newline="\n",
    )
    methods_p = tmp_path / "batch_methods.md"
    quarep_p = tmp_path / "batch_quarep.json"
    rc_bf = cli.main(
        [
            "--no-prefs",
            "--quiet",
            "--batch-folder",
            str(in_dir),
            "--pipeline",
            str(pipe_spec),
            "--set",
            "sigma=2.0",
            "--limit",
            "2",
            "--workers",
            "2",
            "--out-dir",
            str(out_dir),
            "--output-format",
            "tiff",
            "--methods",
            str(methods_p),
            "--quarep-report",
            str(quarep_p),
            "--json",
        ],
        prog="fijera",
    )
    bf_payload = json.loads(capsys.readouterr().out)
    assert rc_bf == 0
    assert bf_payload["total"] == 2
    assert bf_payload["succeeded"] == 2
    assert methods_p.is_file()
    assert quarep_p.is_file()


@pytest.mark.slow
def test_scale_benchmark_suite_smoke() -> None:
    import benchmarks.api_bench as api_bench

    assert "scale" in api_bench.VALID_SUITES
    payload = api_bench.run_all_benchmarks(suite="scale")
    assert payload["suite"] == "scale"
    assert payload["display_free"] is True
    assert len(payload["benchmarks"]) == 7
    names = {r["name"] for r in payload["benchmarks"]}
    assert {
        "scale_2d_1024x1024",
        "scale_2d_2048x2048",
        "scale_2d_rank_mean_2048x2048",
        "scale_3d_64x512x512",
        "scale_3d_watershed",
        "scale_virtual_streaming",
        "scale_parallel_batch_w2",
    } == names



@pytest.mark.parametrize("corrupt", [False, True])
def test_scale_parallel_batch_checks_output_pixels(monkeypatch, corrupt) -> None:
    from benchmarks import api_bench
    from pyfiji.ext import batch

    run_batch = batch.run_batch_folder
    output_dirs = []

    def run_in_process(in_dir, *, workers, **kwargs):
        assert workers == 2
        output_dirs.append(kwargs["out_dir"])
        summary = run_batch(in_dir, workers=1, **kwargs)
        if corrupt:
            output_path = summary["files"][0]["output_path"]
            pixels = tifffile.imread(output_path)
            pixels[0, 0] ^= 1
            tifffile.imwrite(output_path, pixels)
        return summary

    monkeypatch.setattr(batch, "run_batch_folder", run_in_process)
    if corrupt:
        with pytest.raises(AssertionError, match="parallel batch output pixels differ"):
            api_bench._bench_scale_parallel_batch()
    else:
        row = api_bench._bench_scale_parallel_batch()
        assert row.passed
        assert row.peak_kb > 0
    assert len(set(output_dirs)) == 2
