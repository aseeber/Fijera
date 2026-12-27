"""Adversarial regression tests for Tiers 1-3 boundary bugs (Gate 2 Challenger)."""
from __future__ import annotations

import functools
import http.server
import json
import pathlib
import socketserver
import threading

import numpy as np
import pytest
import tifffile

from fijera import api
from pyfiji import __main__ as cli
from pyfiji.ij1 import analyzer
from pyfiji.ij1.results_table import ResultsTable


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def test_cli_batch_json_not_corrupted_by_measure(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--batch --json` stdout must be pure JSON even when a macro calls `Measure`."""
    analyzer.set_results_table(ResultsTable())
    rc = cli.main(
        [
            "--no-prefs",
            "--quiet",
            "--batch",
            "--eval",
            'newImage("t", "8-bit ramp", 16, 16, 1); run("Measure");',
            "--json",
        ],
        prog="fijera",
    )
    cap = capsys.readouterr()
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["ok"] is True
    assert payload["results_count"] == 1


def test_cli_batch_folder_json_not_corrupted_by_measure(
    tmp_path: pathlib.Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """`--batch-folder --json` stdout must be pure JSON even when a macro calls `Measure`."""
    in_dir = tmp_path / "in"
    in_dir.mkdir()
    tifffile.imwrite(in_dir / "img.tif", np.full((8, 8), 42, dtype=np.uint8))

    macro_path = tmp_path / "measure.ijm"
    macro_path.write_text('run("Measure");\n', encoding="utf-8", newline="\n")

    rc = cli.main(
        [
            "--no-prefs",
            "--quiet",
            "--batch-folder",
            str(in_dir),
            "--macro",
            str(macro_path),
            "--results-csv",
            str(tmp_path / "results.csv"),
            "--json",
        ],
        prog="fijera",
    )
    cap = capsys.readouterr()
    assert rc == 0
    payload = json.loads(cap.out)
    assert payload["succeeded"] == 1
    assert len(payload["aggregated_results"]) == 1


def test_open_image_remote_ome_zarr_virtual_returns_virtual_image_plus(
    tmp_path: pathlib.Path,
) -> None:
    """`api.open_image(remote_ome_zarr_url, virtual=True)` must return a virtual ImagePlus."""
    zarr_dir = tmp_path / "remote_sample.ome.zarr"
    expected = np.arange(32 * 32, dtype=np.uint16).reshape(32, 32)
    src = api.from_numpy(expected, title="remote_src")
    try:
        api.save_ome_zarr(src, zarr_dir, pyramid_levels=2, zarr_format=3)
    finally:
        src.close()

    handler = functools.partial(_QuietHandler, directory=str(tmp_path))
    with socketserver.TCPServer(("127.0.0.1", 0), handler) as httpd:
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{port}/remote_sample.ome.zarr"
            imp = api.open_image(url, virtual=True, level=0)
            try:
                assert getattr(imp, "is_virtual", lambda: False)() is True
                assert np.array_equal(api.to_numpy(imp), expected)
            finally:
                imp.close()
        finally:
            httpd.shutdown()
