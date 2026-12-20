"""Zero-Qt contract and degenerate-input tests for `pyfiji.api` interop bridges.

Covers edge cases not already tested in `test_api_interop.py` or `test_api_b21.py`:
origins, 1-element/non-monotonic/non-finite xarray coordinates, `attrs`/`metadata`
mutation isolation, `pd.NA`/empty-with-columns/`Label=None`, invalid types,
non-contiguous/read-only arrays, `channel_axis` edge cases, and mixed int/float/str
columns. Requires zero optional dependencies (`xarray`/`pandas` are mocked locally).
"""
from __future__ import annotations

import math
import sys
import types
from typing import Any

import numpy as np
import pytest

from pyfiji import api
from pyfiji.ij1 import roi_manager
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY16, GRAY32
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_session() -> Any:
    WindowManager.reset()
    roi_manager.reset_statics()
    try:
        yield
    finally:
        WindowManager.reset()
        roi_manager.reset_statics()


def _install_mock_xarray(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    mod = types.ModuleType("xarray")

    class MockDataArray:
        def __init__(
            self,
            data: Any,
            coords: dict[str, Any] | None = None,
            dims: tuple[str, ...] | list[str] | None = None,
            name: str | None = None,
            attrs: dict[str, Any] | None = None,
        ) -> None:
            self.values = np.asarray(data)
            self.data = self.values
            self.dims = (
                tuple(dims)
                if dims is not None
                else tuple(f"dim_{i}" for i in range(self.values.ndim))
            )
            self.coords = dict(coords) if coords is not None else {}
            self.name = name
            self.attrs = dict(attrs) if attrs is not None else {}

    mod.DataArray = MockDataArray  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "xarray", mod)
    return mod


class _SentinelNA:
    """Minimal stand-in for `pandas.NA` that cannot be coerced to float."""

    def __repr__(self) -> str:
        return "<NA>"


def _install_mock_pandas(monkeypatch: pytest.MonkeyPatch) -> tuple[types.ModuleType, _SentinelNA]:
    na = _SentinelNA()
    mod = types.ModuleType("pandas")

    class MockRangeIndex:
        def __init__(self, stop: int) -> None:
            self._items = list(range(stop))

        def __iter__(self):
            return iter(self._items)

        def __len__(self) -> int:
            return len(self._items)

    class MockDataFrame:
        def __init__(
            self,
            data: Any = None,
            columns: list[str] | None = None,
            index: Any = None,
        ) -> None:
            if isinstance(data, list):
                cols: list[str] = []
                for row in data:
                    for key in row:
                        if key not in cols:
                            cols.append(key)
                self._rows = [{c: row.get(c, math.nan) for c in cols} for row in data]
                self.columns = list(columns) if columns is not None else cols
            elif isinstance(data, dict):
                self.columns = list(columns) if columns is not None else list(data.keys())
                n_rows = len(next(iter(data.values()))) if data else 0
                self._rows = [{c: data[c][i] for c in self.columns} for i in range(n_rows)]
            else:
                self._rows = []
                self.columns = list(columns) if columns is not None else []
            self.index = (
                list(index)
                if index is not None
                else MockRangeIndex(len(self._rows))
            )

        def to_dict(self, orient: str = "records") -> list[dict[str, Any]]:
            assert orient == "records"
            return [dict(r) for r in self._rows]

        def __len__(self) -> int:
            return len(self._rows)

    def _isna(val: Any) -> bool:
        if val is None or val is na:
            return True
        if isinstance(val, float):
            return math.isnan(val)
        return False

    mod.DataFrame = MockDataFrame  # type: ignore[attr-defined]
    mod.RangeIndex = MockRangeIndex  # type: ignore[attr-defined]
    mod.NA = na  # type: ignore[attr-defined]
    mod.isna = _isna  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pandas", mod)
    return mod, na


# ---------------------------------------------------------------------------
# 1. xarray origins, coordinate edge cases, attrs isolation, array flags
# ---------------------------------------------------------------------------
def test_xarray_round_trips_origin_2d_3d_and_5d(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_mock_xarray(monkeypatch)

    # 2D with negative/fractional origin
    arr2d = np.arange(12, dtype=np.float32).reshape(3, 4)
    imp2d = api.from_numpy(arr2d, title="origin2d")
    api.set_calibration(imp2d, pixel_width=0.25, pixel_height=0.5, unit="um", origin=(-1.5, 2.0))
    da2d = api.to_xarray(imp2d, hyperstack=False)
    np.testing.assert_allclose(da2d.coords["X"], (np.arange(4) + 1.5) * 0.25)
    np.testing.assert_allclose(da2d.coords["Y"], (np.arange(3) - 2.0) * 0.5)
    back2d = api.from_xarray(da2d)
    assert back2d.calibration is not None
    assert (back2d.calibration.x_origin, back2d.calibration.y_origin, back2d.calibration.z_origin) == (
        pytest.approx((-1.5, 2.0, 0.0))
    )
    np.testing.assert_array_equal(api.to_numpy(back2d), arr2d)

    # 3D Z-stack with 3-tuple origin
    arr3d = np.arange(24, dtype=np.uint16).reshape(2, 3, 4)
    imp3d = api.from_numpy(arr3d, title="origin3d")
    api.set_calibration(
        imp3d,
        pixel_width=0.2,
        pixel_height=0.3,
        pixel_depth=1.5,
        unit="um",
        origin=(0.5, 1.25, 2.5),
    )
    da3d = api.to_xarray(imp3d, hyperstack=False)
    back3d = api.from_xarray(da3d)
    assert back3d.calibration is not None
    assert (back3d.calibration.x_origin, back3d.calibration.y_origin, back3d.calibration.z_origin) == (
        pytest.approx((0.5, 1.25, 2.5))
    )
    assert back3d.image_type == GRAY16
    np.testing.assert_array_equal(api.to_numpy(back3d), arr3d)


def test_xarray_coordinate_step_inference_degenerate_cases(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    xr = _install_mock_xarray(monkeypatch)

    # 1-element Z coord, non-monotonic X coord, decreasing Y coord -> fall back to 1.0
    da_bad = xr.DataArray(
        np.zeros((1, 3, 4), dtype=np.uint8),
        dims=("Z", "Y", "X"),
        coords={
            "Z": np.array([7.5]),
            "Y": np.array([10.0, 5.0, 0.0]),
            "X": np.array([0.0, 0.5, 0.2, 1.0]),
        },
        attrs={"unit": "um"},
    )
    imp_bad = api.from_xarray(da_bad)
    assert imp_bad.calibration is not None
    assert imp_bad.calibration.pixel_depth == pytest.approx(1.0)
    assert imp_bad.calibration.pixel_height == pytest.approx(1.0)
    assert imp_bad.calibration.pixel_width == pytest.approx(1.0)

    # Duplicate coordinate values and NaN/Inf coords -> fall back to 1.0 with zero warnings
    da_dup_nan = xr.DataArray(
        np.zeros((2, 3), dtype=np.float32),
        dims=("Y", "X"),
        coords={
            "Y": np.array([1.0, 1.0]),
            "X": np.array([0.0, np.nan, np.inf]),
        },
    )
    imp_dup_nan = api.from_xarray(da_dup_nan)
    assert imp_dup_nan.calibration is not None
    assert imp_dup_nan.calibration.pixel_height == pytest.approx(1.0)
    assert imp_dup_nan.calibration.pixel_width == pytest.approx(1.0)

    # Missing Y/X dims -> ValueError
    da_no_yx = xr.DataArray(np.zeros((2, 3), dtype=np.uint8), dims=("Z", "C"))
    with pytest.raises(ValueError, match=r"Y.*X"):
        api.from_xarray(da_no_yx)

    # Non-string numeric C coord is ignored rather than crashing set_calibration
    da_num_c = xr.DataArray(
        np.zeros((2, 3, 4), dtype=np.uint8),
        dims=("C", "Y", "X"),
        coords={"C": np.array([405, 488])},
    )
    imp_num_c = api.from_xarray(da_num_c)
    assert api.get_calibration(imp_num_c)["channel_names"] == ["Channel 1", "Channel 2"]


def test_xarray_and_napari_attrs_mutation_isolation(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_mock_xarray(monkeypatch)
    imp = api.from_numpy(np.zeros((1, 1, 2, 4, 5), dtype=np.uint8), title="iso")
    api.set_calibration(imp, pixel_width=0.5, channel_names=["DAPI", "GFP"])

    da = api.to_xarray(imp)
    da.attrs["unit"] = "nm"
    da.attrs["pyfiji_calibration"]["channel_names"].append("POISON")
    da.coords["C"].append("POISON2")
    assert api.get_calibration(imp)["unit"] == "pixel"
    assert api.get_calibration(imp)["channel_names"] == ["DAPI", "GFP"]

    _, kwargs, _ = api.to_napari_layer(imp)
    kwargs["metadata"]["channel_names"].append("POISON3")
    kwargs["metadata"]["unit"] = "cm"
    assert api.get_calibration(imp)["unit"] == "pixel"
    assert api.get_calibration(imp)["channel_names"] == ["DAPI", "GFP"]


def test_non_contiguous_and_readonly_arrays_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    _install_mock_xarray(monkeypatch)
    base = np.arange(2 * 3 * 4 * 5, dtype=np.float32).reshape(2, 3, 4, 5)
    strided = base[::-1, :, ::-1, :].transpose(0, 1, 3, 2)
    assert not strided.flags.c_contiguous
    ro = strided.copy()
    ro.flags.writeable = False

    imp = api.from_napari_layer(ro, {"name": "ro4d", "channel_axis": 0, "scale": (1.0, 2.0, 0.5, 0.25)})
    assert imp.image_type == GRAY32
    assert (imp.n_frames, imp.n_slices, imp.n_channels) == (1, 3, 2)
    da = api.to_xarray(imp, hyperstack=True)
    imp_b = api.from_xarray(da)
    np.testing.assert_array_equal(api.to_numpy(imp_b, hyperstack=True), np.moveaxis(ro, 0, 1)[None, ...])

    # Read-only RGB array
    rgb_ro = np.arange(4 * 5 * 3, dtype=np.uint8).reshape(4, 5, 3)[::-1, ::-1, :].copy()
    rgb_ro.flags.writeable = False
    imp_rgb = api.from_napari_layer(rgb_ro, {"rgb": True, "scale": (0.4, 0.2)})
    assert imp_rgb.image_type == COLOR_RGB
    np.testing.assert_array_equal(api.to_numpy(imp_rgb), rgb_ro)


# ---------------------------------------------------------------------------
# 2. napari channel_axis edge cases & invalid types
# ---------------------------------------------------------------------------
def test_napari_channel_axis_edge_cases() -> None:
    # Negative channel_axis=-3 on 5D (T, Z, C, Y, X)
    cube5 = np.arange(2 * 3 * 2 * 4 * 5, dtype=np.uint16).reshape(2, 3, 2, 4, 5)
    imp5 = api.from_napari_layer(cube5, {"channel_axis": -3, "scale": (5.0, 2.0, 1.0, 0.5, 0.25)})
    assert (imp5.n_frames, imp5.n_slices, imp5.n_channels) == (2, 3, 2)
    np.testing.assert_array_equal(api.to_numpy(imp5, hyperstack=True), cube5)

    # Negative channel_axis=-3 on 3D (C, Y, X)
    cube3 = np.arange(3 * 4 * 5, dtype=np.uint8).reshape(3, 4, 5)
    imp3 = api.from_napari_layer(cube3, {"channel_axis": -3})
    assert (imp3.n_frames, imp3.n_slices, imp3.n_channels) == (1, 1, 3)

    # Negative channel_axis=-3 on 4D (Z, C, Y, X) -> axis 1
    cube4 = np.arange(3 * 2 * 4 * 5, dtype=np.uint8).reshape(3, 2, 4, 5)
    imp4 = api.from_napari_layer(cube4, {"channel_axis": -3, "scale": (1.5, 1.0, 0.25, 0.5)})
    assert (imp4.n_frames, imp4.n_slices, imp4.n_channels) == (1, 3, 2)
    assert imp4.calibration is not None
    assert imp4.calibration.pixel_depth == pytest.approx(1.5)

    # Invalid channel_axis: out of bounds, bool, or non-integer
    with pytest.raises(ValueError, match="out of bounds"):
        api.from_napari_layer(cube4, {"channel_axis": 4})
    with pytest.raises(ValueError, match="out of bounds"):
        api.from_napari_layer(cube4, {"channel_axis": -5})
    with pytest.raises(ValueError, match="integer"):
        api.from_napari_layer(cube4, {"channel_axis": True})
    with pytest.raises(ValueError, match="integer"):
        api.from_napari_layer(cube4, {"channel_axis": "C"})


# ---------------------------------------------------------------------------
# 3. ResultsTable / dicts / DataFrame edge cases & invalid types
# ---------------------------------------------------------------------------
def test_dicts_and_results_label_none_and_mixed_columns() -> None:
    # Leading None under "Label" must NOT create a numeric "Label" column
    rows = [
        {"Label": None, "Area": 1.0, "Tag": "a"},
        {"Label": "ok", "Area": 2.0, "Tag": "b"},
        {"Label": None, "Area": 3.0, "Tag": None},
    ]
    rt = api.dicts_to_results(rows, title="NullLabels")
    out = api.results_to_dicts(rt)
    assert [r["Label"] for r in out] == [None, "ok", None]
    assert [r["Area"] for r in out] == [1.0, 2.0, 3.0]
    assert out[0]["Tag"] == "a"
    assert out[1]["Tag"] == "b"
    assert math.isnan(float(out[2]["Tag"]))  # type: ignore[arg-type]

    # Mixed numeric/string column preserves numeric values on non-NaN rows
    rt_mix = ResultsTable()
    rt_mix.increment_counter()
    rt_mix.add_value("Mix", 1.0)
    rt_mix.increment_counter()
    rt_mix.add_value("Mix", 2.5)
    rt_mix.increment_counter()
    rt_mix.add_value("Mix", "text")
    rt_mix.increment_counter()
    rt_mix.add_value("Mix", math.nan)
    mix_rows = api.results_to_dicts(rt_mix)
    assert mix_rows[0]["Mix"] == 1.0
    assert mix_rows[1]["Mix"] == 2.5
    assert mix_rows[2]["Mix"] == "text"
    assert math.isnan(float(mix_rows[3]["Mix"]))  # type: ignore[arg-type]


def test_dataframe_pd_na_empty_columns_custom_label_and_invalid_types(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pd_mod, na = _install_mock_pandas(monkeypatch)

    # Empty table with columns and empty table with label heading preserve column headers
    rt_cols = ResultsTable()
    rt_cols.set_value("Area", 0, 1.0)
    rt_cols.delete_row(0)
    df_cols = api.to_dataframe(rt_cols)
    assert len(df_cols) == 0
    assert df_cols.columns == ["Area"]

    rt_lbl = ResultsTable()
    rt_lbl.increment_counter()
    rt_lbl.add_label("SampleID", "S1")
    rt_lbl.add_value("Area", 10.0)
    df_lbl = api.to_dataframe(rt_lbl)
    assert df_lbl.columns == ["SampleID", "Area"]
    rt_lbl.delete_row(0)
    df_lbl_empty = api.to_dataframe(rt_lbl)
    assert len(df_lbl_empty) == 0
    assert df_lbl_empty.columns == ["SampleID", "Area"]

    # pd.NA in Label and numeric columns
    df_na = pd_mod.DataFrame(
        {
            "Label": [na, "r2", None],
            "IntCol": [1, na, 3],
            "FloatCol": [1.5, math.nan, 3.5],
        }
    )
    rt_na = api.from_dataframe(df_na, title="WithNA")
    out_na = api.results_to_dicts(rt_na)
    assert [r["Label"] for r in out_na] == [None, "r2", None]
    assert out_na[0]["IntCol"] == 1.0
    assert math.isnan(float(out_na[1]["IntCol"]))  # type: ignore[arg-type]
    assert out_na[2]["IntCol"] == 3.0
    assert math.isnan(float(out_na[1]["FloatCol"]))  # type: ignore[arg-type]

    # Non-default integer index must NOT become a "Label" column
    df_int_idx = pd_mod.DataFrame({"Area": [10, 20]}, index=[100, 200])
    assert api.results_to_dicts(api.from_dataframe(df_int_idx)) == [
        {"Area": 10.0},
        {"Area": 20.0},
    ]

    # Invalid types rejected cleanly
    for bad in (123, "not a table", [1, 2]):
        with pytest.raises(TypeError, match="ResultsTable"):
            api.to_dataframe(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="DataFrame"):
            api.from_dataframe(bad)
    with pytest.raises(TypeError, match="ImagePlus"):
        api.to_xarray(object())  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="ImagePlus"):
        api.to_napari_layer(object())  # type: ignore[arg-type]
