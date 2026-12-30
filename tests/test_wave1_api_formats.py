"""Zero-Qt unit and contract tests for Wave 1 Track 3 (`api-io-formats`)."""
from __future__ import annotations

import ast
import json
import pathlib
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import api, ext
from pyfiji.ext import bioimaging_plugins, doctor, entry_points, readers, tracking
from pyfiji.ij1 import analyzer, executer, macro, menus, opener, prefs
from pyfiji.ij1.calibration import Calibration
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


def _make_gaussian_spot_stack(
    positions_per_frame: list[list[tuple[float, float, float]]],
    shape_hw: tuple[int, int] = (40, 40),
    sigma: float = 1.4,
) -> np.ndarray:
    """Create a synthetic `(T, H, W)` float32 movie with Gaussian blobs `(y, x, amp)`."""
    h, w = shape_hw
    yy, xx = np.mgrid[:h, :w].astype(np.float64)
    frames = np.zeros((len(positions_per_frame), h, w), dtype=np.float32)
    inv_2s2 = 1.0 / (2.0 * sigma * sigma)
    for t, spots in enumerate(positions_per_frame):
        frame = np.zeros((h, w), dtype=np.float64)
        for sy, sx, amp in spots:
            frame += amp * np.exp(-((yy - sy) ** 2 + (xx - sx) ** 2) * inv_2s2)
        frames[t] = frame.astype(np.float32)
    return frames


class _FakeH5Dataset:
    def __init__(self, data: np.ndarray, attrs: dict[str, Any] | None = None) -> None:
        self._data = np.asarray(data)
        self.shape = self._data.shape
        self.dtype = self._data.dtype
        self.attrs: dict[str, Any] = dict(attrs or {})
        self.read_count = 0

    def __getitem__(self, key: Any) -> np.ndarray:
        self.read_count += 1
        return self._data[key]


class _FakeH5Group:
    def __init__(
        self,
        children: dict[str, Any] | None = None,
        attrs: dict[str, Any] | None = None,
    ) -> None:
        self._children: dict[str, Any] = dict(children or {})
        self.attrs: dict[str, Any] = dict(attrs or {})

    def keys(self):
        return self._children.keys()

    def __contains__(self, key: object) -> bool:
        return key in self._children

    def __getitem__(self, key: str) -> Any:
        if "/" in key:
            cur: Any = self
            for part in key.strip("/").split("/"):
                cur = cur[part]
            return cur
        return self._children[key]

    def __enter__(self) -> _FakeH5Group:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None


def _install_fake_h5py(
    monkeypatch: pytest.MonkeyPatch,
    files_by_path: dict[str, _FakeH5Group],
) -> types.ModuleType:
    mod = types.ModuleType("h5py")

    def _open_file(path: str, mode: str = "r") -> _FakeH5Group:
        assert mode == "r"
        resolved = str(pathlib.Path(path))
        if resolved in files_by_path:
            return files_by_path[resolved]
        if path in files_by_path:
            return files_by_path[path]
        raise FileNotFoundError(path)

    mod.File = _open_file  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "h5py", mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Task 1: Deferred executer / OpticalQCResult / ProvenanceRecorder in api.py
# ---------------------------------------------------------------------------


def test_api_defers_executer_and_lazy_class_exports() -> None:
    api_path = SRC_ROOT / "pyfiji" / "api.py"
    tree = ast.parse(api_path.read_text(encoding="utf-8"), filename=str(api_path))
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            names = {alias.name for alias in node.names}
            assert not (mod == "pyfiji.ij1" and "executer" in names), (
                "src/pyfiji/api.py must not eagerly import pyfiji.ij1.executer at module level"
            )
            assert not (mod == "pyfiji.ext.optics" and "OpticalQCResult" in names), (
                "src/pyfiji/api.py must not eagerly import OpticalQCResult at module level"
            )
            assert not (
                mod == "pyfiji.ext.reproducibility" and "ProvenanceRecorder" in names
            ), "src/pyfiji/api.py must not eagerly import ProvenanceRecorder at module level"

    probe = (
        "import sys\n"
        f"sys.path.insert(0, {str(SRC_ROOT)!r})\n"
        "import fijera.api as fapi\n"
        "import pyfiji.api as papi\n"
        "assert 'pyfiji.ext.optics' not in sys.modules\n"
        "assert 'pyfiji.ext.reproducibility' not in sys.modules\n"
        "qt = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') "
        "or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]\n"
        "assert not qt, qt\n"
        "assert 'OpticalQCResult' in dir(fapi) and 'ProvenanceRecorder' in dir(fapi)\n"
        "assert fapi.OpticalQCResult is papi.OpticalQCResult\n"
        "assert fapi.ProvenanceRecorder is papi.ProvenanceRecorder\n"
        "assert 'pyfiji.ext.optics' in sys.modules\n"
        "assert 'pyfiji.ext.reproducibility' in sys.modules\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout

    with pytest.raises(AttributeError):
        _ = api._definitely_nonexistent_symbol_wave1


def test_api_run_still_executes_with_deferred_executer() -> None:
    imp = api.from_numpy(np.full((8, 8), 10, dtype=np.uint8), title="deferred_run")
    api.run("Add...", "value=5", imp=imp)
    assert int(api.to_numpy(imp)[0, 0]) == 15


# ---------------------------------------------------------------------------
# 2. Task 2: Jaqaman split/merge/gap-distance/spacing in track_spots
# ---------------------------------------------------------------------------


def test_track_spots_jaqaman_splits_and_merges_and_provenance() -> None:
    # Mitotic split: 1 spot at (20, 20) in frames 0-1 splits into (20, 17) & (20, 23) in frames 2-4
    split_movie = _make_gaussian_spot_stack(
        [
            [(20.0, 20.0, 200.0)],
            [(20.0, 20.0, 200.0)],
            [(20.0, 16.0, 200.0), (20.0, 24.0, 200.0)],
            [(20.0, 15.0, 200.0), (20.0, 25.0, 200.0)],
            [(20.0, 14.0, 200.0), (20.0, 26.0, 200.0)],
        ]
    )
    tracks_no_split = api.track_spots(
        split_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=6.0,
        min_track_length=2,
        allow_splits=False,
    )
    assert len(tracks_no_split) == 2
    assert all(len(t.splits) == 0 for t in tracks_no_split)

    with api.record_provenance("jaqaman-split") as rec:
        tracks_split = api.track_spots(
            split_movie,
            radius=2.0,
            threshold=10.0,
            max_distance=6.0,
            min_track_length=2,
            allow_splits=True,
            max_split_distance=6.0,
        )
    assert len(tracks_split) == 2
    assert sum(len(t.splits) for t in tracks_split) == 1
    assert any(t.child_ids for t in tracks_split)
    assert any(t.parent_ids for t in tracks_split)
    assert rec.steps[-1]["params"]["allow_splits"] is True
    assert rec.steps[-1]["params"]["max_split_distance"] == 6.0

    # Tight max_split_distance rejects the split
    tracks_tight_split = tracking.track_spots(
        split_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=6.0,
        min_track_length=2,
        allow_splits=True,
        max_split_distance=1.0,
    )
    assert sum(len(t.splits) for t in tracks_tight_split) == 0

    # Merge: 2 spots at (20, 16) & (20, 24) in frames 0-2 merge to (20, 20) in frames 3-4
    merge_movie = _make_gaussian_spot_stack(
        [
            [(20.0, 14.0, 200.0), (20.0, 26.0, 200.0)],
            [(20.0, 15.0, 200.0), (20.0, 25.0, 200.0)],
            [(20.0, 16.0, 200.0), (20.0, 24.0, 200.0)],
            [(20.0, 20.0, 200.0)],
            [(20.0, 20.0, 200.0)],
        ]
    )
    tracks_merge = api.track_spots(
        merge_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=6.0,
        min_track_length=2,
        allow_merges=True,
        max_merge_distance=6.0,
    )
    assert len(tracks_merge) == 2
    assert sum(len(t.merges) for t in tracks_merge) == 1

    tracks_no_merge = api.track_spots(
        merge_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=6.0,
        min_track_length=2,
        allow_merges=True,
        max_merge_distance=1.0,
    )
    assert sum(len(t.merges) for t in tracks_no_merge) == 0


def test_track_spots_max_gap_distance_and_spacing() -> None:
    # Single spot disappears on frame 2 and reappears shifted by 4 px on frame 3
    gap_movie = _make_gaussian_spot_stack(
        [
            [(20.0, 15.0, 200.0)],
            [(20.0, 16.0, 200.0)],
            [],
            [(20.0, 20.0, 200.0)],
            [(20.0, 21.0, 200.0)],
        ]
    )
    unclosed = api.track_spots(
        gap_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=3.0,
        max_gap_frames=1,
        max_gap_distance=2.0,
        min_track_length=2,
    )
    assert len(unclosed) == 2

    closed = api.track_spots(
        gap_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=3.0,
        max_gap_frames=1,
        max_gap_distance=6.0,
        min_track_length=2,
    )
    assert len(closed) == 1
    assert len(closed[0].spots) == 4

    # Anisotropic spacing (2-tuple & 3-tuple) scales linking distance cleanly
    step_movie = _make_gaussian_spot_stack(
        [
            [(20.0, 15.0, 200.0)],
            [(20.0, 18.0, 200.0)],
            [(20.0, 21.0, 200.0)],
        ]
    )
    # 3 px step * sx=2.0 -> 6.0 physical units; max_distance=5.0 rejects, max_distance=7.0 accepts
    assert (
        api.track_spots(
            step_movie,
            radius=2.0,
            threshold=10.0,
            max_distance=5.0,
            min_track_length=2,
            spacing=(1.0, 2.0),
        )
        == []
    )
    spaced_tracks = api.track_spots(
        step_movie,
        radius=2.0,
        threshold=10.0,
        max_distance=7.0,
        min_track_length=2,
        spacing=(1.0, 1.0, 2.0),
    )
    assert len(spaced_tracks) == 1
    assert spaced_tracks[0].total_distance == pytest.approx(12.0, abs=0.4)

    for bad_spacing in ((0.0, 1.0, 1.0), (-1.0, 1.0), (True, 1.0), (1.0,), "1,1,1"):
        with pytest.raises(ValueError, match="spacing"):
            api.track_spots(step_movie, spacing=bad_spacing)  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. Task 3: Pyramidal SVS/QPTIFF/TIFF, LSM, lazy h5py IMS/H5, doctor updates
# ---------------------------------------------------------------------------


def test_pyramidal_svs_qptiff_and_non_ome_tiff_levels_and_metadata(
    tmp_path: pathlib.Path,
) -> None:
    # 1. Aperio SVS multi-resolution pyramid with MPP=0.25 + Thumbnail series
    svs_path = tmp_path / "slide.svs"
    with tifffile.TiffWriter(str(svs_path)) as tw:
        tw.write(
            np.full((64, 64, 3), 10, dtype=np.uint8),
            tile=(16, 16),
            description="Aperio Image Library v12.0\n64x64|MPP = 0.25",
            metadata=None,
        )
        tw.write(
            np.full((16, 16, 3), 20, dtype=np.uint8),
            description="Aperio thumbnail",
            metadata=None,
        )
        tw.write(np.full((32, 32, 3), 30, dtype=np.uint8), tile=(16, 16), metadata=None)
        tw.write(np.full((16, 16, 3), 40, dtype=np.uint8), tile=(16, 16), metadata=None)

    meta_svs = api.inspect_metadata(svs_path)
    assert meta_svs["format"] == "SVS"
    assert meta_svs["pyramid_levels"] == 3
    assert meta_svs["level_shapes"] == [[64, 64, 3], [32, 32, 3], [16, 16, 3]]
    assert meta_svs["voxel_size"]["x"] == pytest.approx(0.25)
    assert meta_svs["unit"] == "µm"
    assert meta_svs["series_count"] == 2
    json.dumps(meta_svs)

    imp_l0 = api.open_image(svs_path, level=0)
    imp_l1 = api.open_image(svs_path, level=1)
    imp_l2 = api.open_image(svs_path, level=2)
    imp_v1 = api.open_image(svs_path, virtual=True, level=1)
    imp_thumb = api.open_image(svs_path, scene=1)
    try:
        assert imp_l0.image_type == COLOR_RGB and (imp_l0.height, imp_l0.width) == (64, 64)
        assert imp_l0.calibration.pixel_width == pytest.approx(0.25)
        assert (imp_l1.height, imp_l1.width) == (32, 32)
        assert imp_l1.calibration.pixel_width == pytest.approx(0.5)
        assert int(api.to_numpy(imp_l1)[0, 0, 0]) == 30
        assert (imp_l2.height, imp_l2.width) == (16, 16)
        assert imp_l2.calibration.pixel_width == pytest.approx(1.0)
        assert int(api.to_numpy(imp_l2)[0, 0, 0]) == 40
        assert (imp_v1.height, imp_v1.width) == (32, 32)
        assert imp_v1.planes.is_virtual()
        assert int(api.to_numpy(imp_v1)[0, 0, 0]) == 30
        assert (imp_thumb.height, imp_thumb.width) == (16, 16)
        assert int(api.to_numpy(imp_thumb)[0, 0, 0]) == 20
    finally:
        imp_v1.close()

    with pytest.raises(ValueError, match="level=5"):
        api.open_image(svs_path, level=5)

    # 2. Multi-channel QPTIFF with PerkinElmer XML descriptions + level 1
    qpt_path = tmp_path / "panel.qptiff"

    def qpi_desc(name: str) -> str:
        return f"<PerkinElmer-QPI-ImageDescription><Name>{name}</Name></PerkinElmer-QPI-ImageDescription>"
    with tifffile.TiffWriter(str(qpt_path)) as tw:
        tw.write(
            np.full((64, 64), 110, dtype=np.uint16),
            tile=(16, 16),
            description=qpi_desc("DAPI"),
            resolution=(40000.0, 40000.0),
            resolutionunit=3,
            metadata=None,
        )
        tw.write(
            np.full((64, 64), 220, dtype=np.uint16),
            tile=(16, 16),
            description=qpi_desc("GFP"),
            resolution=(40000.0, 40000.0),
            resolutionunit=3,
            metadata=None,
        )
        tw.write(np.full((16, 16, 3), 50, dtype=np.uint8), description="Thumbnail", metadata=None)
        tw.write(np.full((32, 32), 111, dtype=np.uint16), tile=(16, 16), subfiletype=1, metadata=None)
        tw.write(np.full((32, 32), 222, dtype=np.uint16), tile=(16, 16), subfiletype=1, metadata=None)

    meta_qpt = api.inspect_metadata(qpt_path)
    assert meta_qpt["format"] == "QPTIFF"
    assert meta_qpt["pyramid_levels"] == 2
    assert meta_qpt["channels"] == ["DAPI", "GFP"]
    assert meta_qpt["level_shapes"] == [[2, 64, 64], [2, 32, 32]]

    q0 = api.open_image(qpt_path, level=0)
    q1 = api.open_image(qpt_path, level=1)
    qv1 = api.open_image(qpt_path, virtual=True, level=1)
    try:
        assert (q0.n_channels, q0.height, q0.width) == (2, 64, 64)
        assert api.get_calibration(q0)["channel_names"] == ["DAPI", "GFP"]
        assert (q1.n_channels, q1.height, q1.width) == (2, 32, 32)
        assert int(q1.plane(c=1)[0, 0]) == 111
        assert int(q1.plane(c=2)[0, 0]) == 222
        assert (qv1.height, qv1.width) == (32, 32)
        assert qv1.planes.is_virtual()
    finally:
        qv1.close()

    # 3. Non-OME pyramidal plain TIFF via subifds
    pyr_tif = tmp_path / "plain_pyramid.tif"
    with tifffile.TiffWriter(str(pyr_tif)) as tw:
        tw.write(np.full((32, 32), 7, dtype=np.uint8), subifds=1, metadata=None)
        tw.write(np.full((16, 16), 9, dtype=np.uint8), subfiletype=1, metadata=None)

    meta_pyr = api.inspect_metadata(pyr_tif)
    assert meta_pyr["format"] == "TIFF"
    assert meta_pyr["pyramid_levels"] == 2
    assert meta_pyr["level_shapes"] == [[32, 32], [16, 16]]
    t1 = api.open_image(pyr_tif, level=1)
    assert (t1.height, t1.width) == (16, 16)
    assert int(api.to_numpy(t1)[0, 0]) == 9


def test_lsm_reader_tiff_fallback_and_zeiss_metadata(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # 1. TIFF-structured .lsm opens cleanly through api.open_image and opener.open_image
    lsm_path = tmp_path / "confocal.lsm"
    vol = np.arange(2 * 8 * 10, dtype=np.uint16).reshape(2, 8, 10)
    tifffile.imwrite(str(lsm_path), vol, metadata=None)

    readers.install()
    try:
        imp = api.open_image(lsm_path)
        assert imp.image_type == GRAY16
        assert (imp.n_slices, imp.height, imp.width) == (2, 8, 10)
        assert np.array_equal(api.to_numpy(imp), vol)

        imp_opener = opener.open_image(lsm_path)
        assert imp_opener is not None
        assert np.array_equal(api.to_numpy(imp_opener), vol)

        meta = api.inspect_metadata(lsm_path)
        assert meta["format"] == "LSM"
        assert meta["shape"] == [2, 8, 10]
    finally:
        readers.uninstall()

    # 2. Zeiss CZ_LSMINFO metadata (meters -> µm, TimeIntervall -> s, ChannelNames, P-axis scene)
    class _FakeSeries:
        def __init__(self, arr: np.ndarray, axes: str, name: str = "Main") -> None:
            self._arr = arr
            self.shape = arr.shape
            self.dtype = arr.dtype
            self.axes = axes
            self.name = name
            self.levels = (self,)
            self.pages = ()

        def asarray(self) -> np.ndarray:
            return self._arr

    lsm_cube = np.zeros((2, 2, 2, 6, 8), dtype=np.uint16)  # P, C, Z, Y, X
    lsm_cube[0, 1, 1, 2, 3] = 123
    lsm_cube[1, 0, 0, 1, 1] = 456

    class _FakeLsmTiffFile:
        def __init__(self, *_a: Any, **_kw: Any) -> None:
            self.is_ome = False
            self.is_imagej = False
            self.is_svs = False
            self.is_qpi = False
            self.is_lsm = True
            self.ome_metadata = None
            self.lsm_metadata = {
                "VoxelSizeX": 0.25e-6,
                "VoxelSizeY": 0.25e-6,
                "VoxelSizeZ": 1.0e-6,
                "TimeIntervall": 3.5,
                "ChannelColors": {"ChannelNames": ["DAPI", "AF488"]},
            }
            self.series = [_FakeSeries(lsm_cube, "PCZYX", "Main")]
            self.pages = ()

        def __enter__(self) -> _FakeLsmTiffFile:
            return self

        def __exit__(self, *_a: Any) -> None:
            return None

    monkeypatch.setattr(tifffile, "TiffFile", _FakeLsmTiffFile)
    imp_p1 = api.open_image(lsm_path, scene=1)
    assert (imp_p1.n_channels, imp_p1.n_slices, imp_p1.height, imp_p1.width) == (2, 2, 6, 8)
    assert int(imp_p1.plane(c=1, z=1)[1, 1]) == 456
    assert imp_p1.calibration.pixel_width == pytest.approx(0.25)
    assert imp_p1.calibration.pixel_depth == pytest.approx(1.0)
    assert imp_p1.calibration.unit == "µm"
    assert imp_p1.calibration.frame_interval == pytest.approx(3.5)
    assert imp_p1.calibration.time_unit == "s"
    assert api.get_calibration(imp_p1)["channel_names"] == ["DAPI", "AF488"]

    meta_lsm = api.inspect_metadata(lsm_path)
    assert meta_lsm["format"] == "LSM"
    assert meta_lsm["voxel_size"] == {
        "x": pytest.approx(0.25),
        "y": pytest.approx(0.25),
        "z": pytest.approx(1.0),
        "t": pytest.approx(3.5),
    }
    assert meta_lsm["channels"] == ["DAPI", "AF488"]


def test_h5_ims_missing_h5py_error_and_mocked_imaris_and_generic_h5(
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exts = readers.supported_extensions()
    for expected in (".lsm", ".svs", ".qptiff", ".ims", ".h5"):
        assert expected in exts

    ims_path = tmp_path / "embryo.ims"
    h5_path = tmp_path / "dataset.h5"
    ims_path.write_bytes(b"fake-ims")
    h5_path.write_bytes(b"fake-h5")

    # 1. Missing h5py yields a clean, actionable ImportError
    orig_import = readers.importlib.import_module

    def _block_h5py(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "h5py":
            raise ImportError("No module named 'h5py'")
        return orig_import(name, *args, **kwargs)

    monkeypatch.setattr(readers.importlib, "import_module", _block_h5py)
    with pytest.raises(ImportError) as exc_open:
        api.open_image(ims_path)
    assert "h5py" in str(exc_open.value)
    assert 'pip install "fijera[science]"' in str(exc_open.value)
    assert "pip install h5py" in str(exc_open.value)

    with pytest.raises(ImportError, match="h5py"):
        api.inspect_metadata(h5_path)

    monkeypatch.setattr(readers.importlib, "import_module", orig_import)

    # 2. Mocked Imaris (.ims) with 2 resolution levels, S1 char attrs, padding crop, & channel colors
    # Padded dataset is (4, 16, 16) while true Image size is Z=3, Y=12, X=14
    ds_l0_c0 = _FakeH5Dataset(np.full((4, 16, 16), 101, dtype=np.uint16))
    ds_l0_c1 = _FakeH5Dataset(np.full((4, 16, 16), 202, dtype=np.uint16))
    ds_l1_c0 = _FakeH5Dataset(np.full((2, 6, 7), 51, dtype=np.uint16))
    ds_l1_c1 = _FakeH5Dataset(np.full((2, 6, 7), 62, dtype=np.uint16))

    def s1(s: str) -> np.ndarray:
        return np.array([ch.encode("ascii") for ch in s], dtype="|S1")
    fake_ims = _FakeH5Group(
        {
            "DataSet": _FakeH5Group(
                {
                    "ResolutionLevel 0": _FakeH5Group(
                        {
                            "TimePoint 0": _FakeH5Group(
                                {
                                    "Channel 0": _FakeH5Group({"Data": ds_l0_c0}),
                                    "Channel 1": _FakeH5Group({"Data": ds_l0_c1}),
                                }
                            )
                        }
                    ),
                    "ResolutionLevel 1": _FakeH5Group(
                        {
                            "TimePoint 0": _FakeH5Group(
                                {
                                    "Channel 0": _FakeH5Group({"Data": ds_l1_c0}),
                                    "Channel 1": _FakeH5Group({"Data": ds_l1_c1}),
                                }
                            )
                        }
                    ),
                }
            ),
            "DataSetInfo": _FakeH5Group(
                {
                    "Image": _FakeH5Group(
                        attrs={
                            "X": s1("14"),
                            "Y": s1("12"),
                            "Z": s1("3"),
                            "ExtMin0": s1("0.0"),
                            "ExtMax0": s1("7.0"),
                            "ExtMin1": s1("0.0"),
                            "ExtMax1": s1("6.0"),
                            "ExtMin2": s1("0.0"),
                            "ExtMax2": s1("4.5"),
                            "Unit": s1("um"),
                        }
                    ),
                    "Channel 0": _FakeH5Group(
                        attrs={"Name": s1("DAPI"), "Color": s1("0.0 0.0 1.0")}
                    ),
                    "Channel 1": _FakeH5Group(
                        attrs={"Name": s1("GFP"), "Color": s1("0.0 1.0 0.0")}
                    ),
                }
            ),
        }
    )

    # 3. Mocked generic multi-dataset HDF5 (.h5)
    raw_h5 = np.arange(3 * 8 * 10, dtype=np.uint16).reshape(3, 8, 10)
    mask_h5 = np.full((8, 10), 7, dtype=np.uint8)
    ds_raw = _FakeH5Dataset(
        raw_h5,
        attrs={"axes": "ZYX", "element_size_um": [1.5, 0.25, 0.25]},
    )
    ds_mask = _FakeH5Dataset(mask_h5, attrs={"axes": "YX"})
    fake_h5 = _FakeH5Group(
        {
            "raw": ds_raw,
            "seg": _FakeH5Group({"mask": ds_mask}),
        }
    )

    _install_fake_h5py(
        monkeypatch,
        {str(ims_path): fake_ims, str(h5_path): fake_h5},
    )

    # Header-only inspect_metadata does not slice pixel data
    meta_ims = api.inspect_metadata(ims_path)
    assert ds_l0_c0.read_count == 0 and ds_l1_c0.read_count == 0
    assert meta_ims["format"] == "IMS"
    assert meta_ims["pyramid_levels"] == 2
    assert meta_ims["dims"] == {"x": 14, "y": 12, "z": 3, "c": 2, "t": 1}
    assert meta_ims["voxel_size"]["x"] == pytest.approx(0.5)
    assert meta_ims["voxel_size"]["y"] == pytest.approx(0.5)
    assert meta_ims["voxel_size"]["z"] == pytest.approx(1.5)
    assert meta_ims["unit"] == "µm"
    assert meta_ims["channels"] == ["DAPI", "GFP"]
    assert meta_ims["channel_colors"] == ["#0000FF", "#00FF00"]
    assert meta_ims["level_shapes"] == [[1, 3, 2, 12, 14], [1, 2, 2, 6, 7]]
    json.dumps(meta_ims)

    imp_ims0 = api.open_image(ims_path, level=0)
    assert (imp_ims0.n_frames, imp_ims0.n_slices, imp_ims0.n_channels, imp_ims0.height, imp_ims0.width) == (
        1,
        3,
        2,
        12,
        14,
    )
    assert int(imp_ims0.plane(c=1, z=1)[0, 0]) == 101
    assert int(imp_ims0.plane(c=2, z=3)[0, 0]) == 202
    assert imp_ims0.calibration.pixel_width == pytest.approx(0.5)
    assert imp_ims0.calibration.pixel_depth == pytest.approx(1.5)
    assert api.get_calibration(imp_ims0)["channel_names"] == ["DAPI", "GFP"]
    assert imp_ims0.composite

    imp_ims1 = api.open_image(ims_path, level=1)
    assert (imp_ims1.n_slices, imp_ims1.n_channels, imp_ims1.height, imp_ims1.width) == (2, 2, 6, 7)
    assert int(imp_ims1.plane(c=1, z=1)[0, 0]) == 51
    assert int(imp_ims1.plane(c=2, z=2)[0, 0]) == 62
    assert imp_ims1.calibration.pixel_width == pytest.approx(1.0)
    assert imp_ims1.calibration.pixel_depth == pytest.approx(2.25)

    with pytest.raises(ValueError, match="level=4"):
        api.open_image(ims_path, level=4)

    # Generic .h5 inspection, list_scenes, and scene selection
    meta_h5 = api.inspect_metadata(h5_path)
    assert ds_raw.read_count == 0 and ds_mask.read_count == 0
    assert meta_h5["format"] == "HDF5"
    assert meta_h5["series_count"] == 2
    assert meta_h5["voxel_size"]["x"] == pytest.approx(0.25)
    assert meta_h5["voxel_size"]["z"] == pytest.approx(1.5)
    scenes_h5 = api.list_scenes(h5_path)
    assert [s["name"] for s in scenes_h5] == ["raw", "seg/mask"]

    imp_h5_raw = api.open_image(h5_path)
    assert np.array_equal(api.to_numpy(imp_h5_raw), raw_h5)
    assert imp_h5_raw.calibration.pixel_depth == pytest.approx(1.5)

    imp_h5_mask = api.open_image(h5_path, scene="seg/mask")
    assert np.array_equal(api.to_numpy(imp_h5_mask), mask_h5)

    with pytest.raises(ValueError, match="level=1"):
        api.open_image(h5_path, level=1)


def test_doctor_classifies_lsm_svs_qptiff_and_ims_h5(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert ".lsm" in doctor.CORE_EXTENSIONS
    assert ".svs" in doctor.CORE_EXTENSIONS
    assert ".qptiff" in doctor.CORE_EXTENSIONS
    for moved in (".lsm", ".svs", ".ims"):
        assert moved not in doctor.UNSUPPORTED_EXTENSIONS

    for suffix in (".lsm", ".svs", ".qptiff"):
        report = doctor.check_macro_text(f'open("sample{suffix}");')
        (row,) = report["findings"]
        assert row["status"] == "supported", (suffix, row)
        assert report["ok"] is True

    monkeypatch.setattr(doctor, "_backend_available", lambda _ext, module: False)
    for suffix in (".ims", ".h5"):
        report = doctor.check_macro_text(f'open("sample{suffix}");')
        (row,) = report["findings"]
        assert row["status"] == "needs_extra", (suffix, row)
        assert "'h5py'" in row["message"]
        assert "fijera[science]" in row["message"]
        assert report["ok"] is False

    monkeypatch.setattr(
        doctor, "_backend_available", lambda _ext, module: module == "h5py"
    )
    for suffix in (".ims", ".h5"):
        report = doctor.check_macro_text(f'open("sample{suffix}");')
        (row,) = report["findings"]
        assert row["status"] == "supported", (suffix, row)
        assert report["ok"] is True

    # Still-unsupported proprietary formats remain classified unsupported_format
    for suffix in (".vsi", ".oir", ".ndpi", ".sld"):
        report = doctor.check_macro_text(f'open("sample{suffix}");')
        (row,) = report["findings"]
        assert row["status"] == "unsupported_format"


# ---------------------------------------------------------------------------
# 4. Task 4: All 15 curated fijera.api exports work end-to-end (231 exports)
# ---------------------------------------------------------------------------


def test_all_15_curated_api_exports_end_to_end(tmp_path: pathlib.Path) -> None:
    import fijera.api as fapi

    curated = (
        "costes_significance",
        "li_icq",
        "cytofluorogram",
        "measure_objects_3d",
        "expand_labels",
        "nearest_neighbor_distances",
        "clark_evans_index",
        "surface_area_3d",
        "sphericity_3d",
        "estimate_shading",
        "apply_shift",
        "compute_fret_ratio",
        "blend_tiles",
        "ProvenanceRecorder",
        "save_numpy",
    )
    assert len(fapi.__all__) == 247  # Wave 4A+4B: +6 exports (241 -> 247; Wave 3 was 233 -> 241)
    for name in curated:
        assert name in fapi.__all__
        assert getattr(fapi, name) is getattr(api, name)

    # Colocalization: costes_significance, li_icq, cytofluorogram
    rng = np.random.default_rng(7)
    ch1 = rng.uniform(10.0, 100.0, size=(24, 24)).astype(np.float32)
    ch2 = (ch1 * 1.5 + rng.normal(0.0, 2.0, size=(24, 24))).astype(np.float32)
    imp1 = fapi.from_numpy(ch1, title="c1")
    imp2 = fapi.from_numpy(ch2, title="c2")
    p_val = fapi.costes_significance(imp1, imp2, psf_radius=2, n_randomizations=10, seed=1)
    assert 0.0 <= p_val <= 1.0
    icq = fapi.li_icq(imp1, imp2)
    assert 0.3 < icq <= 0.5
    hist2d, e1, e2 = fapi.cytofluorogram(imp1, imp2, bins=16)
    assert hist2d.shape == (16, 16) and len(e1) == 17 and len(e2) == 17

    # 3D morphology & object measurement: measure_objects_3d, surface_area_3d, sphericity_3d
    labels3d = np.zeros((10, 10, 10), dtype=np.int32)
    labels3d[2:7, 2:7, 2:7] = 1
    rows3d = fapi.measure_objects_3d(labels3d, spacing=(1.0, 1.0, 1.0), unit="µm")
    assert len(rows3d) == 1 and rows3d[0]["voxel_count"] == 125
    sa = fapi.surface_area_3d(labels3d > 0, voxel_size=(1.0, 1.0, 1.0))
    assert isinstance(sa, float) and sa == pytest.approx(150.0)
    sph = fapi.sphericity_3d(125.0, sa)
    assert 0.0 < sph <= 1.0

    # Segmentation & spatial statistics: expand_labels, nearest_neighbor_distances, clark_evans_index
    lbl2d = np.zeros((20, 20), dtype=np.int32)
    lbl2d[5, 5] = 1
    lbl2d[14, 14] = 2
    expanded = fapi.expand_labels(lbl2d, distance=3.0)
    assert np.count_nonzero(expanded == 1) > 1 and np.count_nonzero(expanded == 2) > 1
    pts = np.array([[2.0, 2.0], [2.0, 6.0], [8.0, 2.0], [8.0, 6.0]], dtype=np.float64)
    nnd = fapi.nearest_neighbor_distances(pts)
    assert nnd.shape == (4,) and np.allclose(nnd, 4.0)
    r_ce = fapi.clark_evans_index(pts, bounds=(0.0, 10.0, 0.0, 10.0))
    assert np.isfinite(r_ce) and r_ce > 0.0

    # Shading, shift, FRET ratio, tile blending
    yy, xx = np.mgrid[:24, :24].astype(np.float64)
    shaded = (100.0 + 0.5 * xx + 0.25 * yy).astype(np.float32)
    flat, dark = fapi.estimate_shading(shaded, poly_order=1)
    assert flat.shape == (24, 24) and dark.shape == (24, 24)

    dot = np.zeros((16, 16), dtype=np.float32)
    dot[6, 6] = 100.0
    shifted = fapi.apply_shift(dot, (2.0, 3.0))
    assert shifted[8, 9] == pytest.approx(100.0, abs=1e-4)

    donor = np.full((12, 12), 50.0, dtype=np.float32)
    acceptor = np.full((12, 12), 100.0, dtype=np.float32)
    ratio_map, ratio_stats = fapi.compute_fret_ratio(donor, acceptor)
    assert ratio_map.shape == (12, 12) and ratio_stats["mean"] == pytest.approx(2.0)

    t_a = np.full((8, 8), 10.0, dtype=np.float32)
    t_b = np.full((8, 8), 20.0, dtype=np.float32)
    mosaic = fapi.blend_tiles([t_a, t_b], [(0.0, 0.0), (0.0, 6.0)], blend="linear")
    assert mosaic.shape == (8, 14)

    # ProvenanceRecorder & save_numpy
    npz_path = tmp_path / "saved.npz"
    cal = Calibration()
    cal.pixel_width = 0.5
    cal.pixel_height = 0.5
    cal.set_unit("µm")
    imp_save = fapi.from_numpy(np.arange(16, dtype=np.uint16).reshape(4, 4), title="np_out", calibration=cal)
    with fapi.ProvenanceRecorder("curated-check") as rec:
        out = fapi.save_numpy(imp_save, npz_path, compressed=True)
    assert out == npz_path and npz_path.is_file()
    assert any(step["name"] == "save_numpy" for step in rec.steps)
    reopened = fapi.open_image(npz_path)
    assert np.array_equal(fapi.to_numpy(reopened), fapi.to_numpy(imp_save))
    assert reopened.calibration.pixel_width == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# 5. Task 5: Opt-in src/pyfiji/ext/bioimaging_plugins.py
# ---------------------------------------------------------------------------


@pytest.fixture()
def _isolated_plugin_registry(tmp_path: pathlib.Path):
    saved_commands = dict(executer.COMMANDS)
    saved_derived = dict(executer.DERIVED_FROM)
    saved_reg = set(entry_points._REGISTERED_LABELS)
    saved_hooks = set(entry_points._HOOKS_RUN)
    prefs.reset()
    prefs.set_home_dir(str(tmp_path))
    menus.reset_menu_bar()
    menus.menu_bar()
    WindowManager.reset()
    analyzer.get_results_table().reset()
    IJ.logs.clear()
    IJ.statuses.clear()
    IJ.get_error_message()
    try:
        yield tmp_path
    finally:
        executer.COMMANDS.clear()
        executer.COMMANDS.update(saved_commands)
        executer.DERIVED_FROM.clear()
        executer.DERIVED_FROM.update(saved_derived)
        entry_points._REGISTERED_LABELS.clear()
        entry_points._REGISTERED_LABELS.update(saved_reg)
        entry_points._HOOKS_RUN.clear()
        entry_points._HOOKS_RUN.update(saved_hooks)
        menus.reset_menu_bar()
        WindowManager.reset()
        analyzer.get_results_table().reset()
        macro.set_options(None)
        IJ.logs.clear()
        IJ.statuses.clear()
        IJ.get_error_message()


def test_bioimaging_plugins_provenance_opt_in_and_idempotency(
    _isolated_plugin_registry: pathlib.Path,
) -> None:
    mod_path = SRC_ROOT / "pyfiji" / "ext" / "bioimaging_plugins.py"
    first_doc_line = (ast.get_docstring(ast.parse(mod_path.read_text(encoding="utf-8"))) or "").splitlines()[0]
    assert first_doc_line.startswith("NOT A TRANSCRIPTION — ")

    expected_labels = [label for label, _cls in bioimaging_plugins.PLUGIN_SPECS]
    assert len(expected_labels) == 11

    # 1. Bare ext.install() MUST NOT auto-register bioimaging suite (ADR 0023 invented == 0)
    ext.install(menus=menus, entry_points_provider=[])
    for label in expected_labels:
        assert label not in menus.get_commands()
        assert label not in executer.COMMANDS

    # 2. Headless install_bioimaging_suite(menus=None) registers all 11 commands idempotently
    first_headless = bioimaging_plugins.install_bioimaging_suite(menus=None)
    assert first_headless == expected_labels
    for label in expected_labels:
        assert label in executer.COMMANDS
        assert label not in menus.get_commands()
    assert bioimaging_plugins.install_bioimaging_suite(menus=None) == []

    # 3. Menu install adds all 11 rows under Plugins>Fijera Bioimaging idempotently
    first_gui = bioimaging_plugins.install_bioimaging_suite(menus=menus)
    assert first_gui == expected_labels
    submenu = menus.find_menu("Plugins > Fijera Bioimaging")
    assert submenu is not None
    menu_labels = [item.label for item in submenu.items]
    for label in expected_labels:
        assert label in menu_labels
    assert bioimaging_plugins.install_bioimaging_suite(menus=menus) == []


def test_bioimaging_plugins_headless_execution_and_zero_qt_subprocess(
    _isolated_plugin_registry: pathlib.Path,
) -> None:
    tmp_path = _isolated_plugin_registry
    bioimaging_plugins.install_bioimaging_suite(menus=None)

    # Execute Save as OME-TIFF + Open Virtual TIFF / OME-TIFF + Save as OME-Zarr + Deconvolution
    img = np.zeros((2, 16, 16), dtype=np.uint16)
    img[:, 8, 8] = 500
    imp = api.from_numpy(img, title="suite_specimen", show=True)
    WindowManager.set_current_image(imp)

    ome_out = tmp_path / "suite_out.ome.tif"
    api.run(
        bioimaging_plugins.SAVE_COMMAND_LABEL,
        f"output_path=[{ome_out}] compression=None",
    )
    assert ome_out.is_file()

    zarr_out = tmp_path / "suite_out.ome.zarr"
    api.run(
        bioimaging_plugins.SAVE_ZARR_COMMAND_LABEL,
        f"output_path=[{zarr_out}] levels=1",
    )
    assert zarr_out.is_dir()

    api.run(
        bioimaging_plugins.OPEN_COMMAND_LABEL,
        f"file_path=[{ome_out}] cache_size=2",
    )
    virt = api.active_image()
    assert virt is not None and virt.planes.is_virtual()
    virt.close()

    # Deconvolution & LAP Particle Tracking commands via api.run
    WindowManager.set_current_image(imp)
    api.run(
        bioimaging_plugins.DECONVOLUTION_LABEL,
        "method=Wiener psf_type=Gaussian psf_size=5 psf_sigma=1.0 wiener_balance=0.05",
    )
    deconv_imp = api.active_image()
    assert deconv_imp is not None and deconv_imp is not imp

    movie = _make_gaussian_spot_stack(
        [[(20.0, 15.0, 200.0)], [(20.0, 17.0, 200.0)], [(20.0, 19.0, 200.0)]]
    )
    movie_imp = api.from_numpy(movie, title="spots_movie", show=True)
    WindowManager.set_current_image(movie_imp)
    api.run(
        bioimaging_plugins.LAP_TRACKING_LABEL,
        "detector=LoG spot_radius=2.0 quality_threshold=10.0 max_distance=6.0 min_track_length=2",
    )
    rows = api.results_to_dicts()
    assert len(rows) == 3

    # Zero-Qt subprocess check
    probe = (
        "import sys\n"
        f"sys.path.insert(0, {str(SRC_ROOT)!r})\n"
        "from pyfiji.ext.bioimaging_plugins import install_bioimaging_suite\n"
        "labels = install_bioimaging_suite(menus=None)\n"
        "assert len(labels) == 11\n"
        "assert install_bioimaging_suite(menus=None) == []\n"
        "qt = [m for m in sys.modules if m in ('PySide6', 'shiboken6', 'pyfiji.ui') "
        "or m.startswith(('PySide6.', 'shiboken6.', 'pyfiji.ui.'))]\n"
        "assert not qt, qt\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
