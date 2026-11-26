"""Tests for B21-3 `pyfiji.api` conveniences: `batch_process`, `to_dataframe`,
`from_dataframe`, and `show_overlay`, plus display-free subprocess verification.
"""
from __future__ import annotations

import builtins
import math
import os
import pathlib
import subprocess
import sys
import types
from typing import Any

import numpy as np
import pytest
import tifffile

from pyfiji import api
from pyfiji.ij1 import analyzer, macro, roi as roi_module
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.results_table import ResultsTable
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.window_manager import WindowManager

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC_ROOT = REPO_ROOT / "src"


@pytest.fixture(autouse=True)
def _clean_state():
    WindowManager.reset()
    analyzer.set_results_table(None)
    IJ.logs.clear()
    IJ.get_error_message()
    macro.reset_abort()
    macro.set_options(None)
    try:
        yield
    finally:
        WindowManager.reset()
        analyzer.set_results_table(None)
        IJ.logs.clear()
        IJ.get_error_message()
        macro.reset_abort()
        macro.set_options(None)


def _install_mock_pandas(monkeypatch: pytest.MonkeyPatch) -> types.ModuleType:
    """Install a lightweight pure-Python mock `pandas` module."""
    mod = types.ModuleType("pandas")

    class RangeIndex:
        def __init__(self, stop: int) -> None:
            self._vals = list(range(stop))

        def __iter__(self):
            return iter(self._vals)

        def __len__(self) -> int:
            return len(self._vals)

    class MockDataFrame:
        def __init__(
            self,
            data: Any = None,
            *,
            columns: list[str] | None = None,
            index: Any = None,
        ) -> None:
            if data is None:
                self._records: list[dict[str, Any]] = []
                self.columns = list(columns) if columns is not None else []
            elif isinstance(data, list):
                self._records = [dict(row) for row in data]
                if columns is not None:
                    self.columns = list(columns)
                elif self._records:
                    seen: list[str] = []
                    for row in self._records:
                        for k in row.keys():
                            if k not in seen:
                                seen.append(k)
                    self.columns = seen
                else:
                    self.columns = []
            elif isinstance(data, dict):
                self.columns = list(columns) if columns is not None else list(data.keys())
                n_rows = len(next(iter(data.values()))) if data else 0
                self._records = [
                    {col: data[col][i] for col in self.columns} for i in range(n_rows)
                ]
            else:
                raise TypeError(f"Unsupported mock DataFrame input: {type(data)}")

            self.index = list(index) if index is not None else RangeIndex(len(self._records))

        def __len__(self) -> int:
            return len(self._records)

        def __getitem__(self, col: str) -> list[Any]:
            return [row.get(col) for row in self._records]

        def to_dict(self, orient: str = "records") -> list[dict[str, Any]]:
            assert orient == "records"
            return [dict(row) for row in self._records]

    def isna(val: Any) -> bool:
        if val is None:
            return True
        if isinstance(val, float):
            return math.isnan(val)
        return False

    mod.DataFrame = MockDataFrame  # type: ignore[attr-defined]
    mod.RangeIndex = RangeIndex  # type: ignore[attr-defined]
    mod.isna = isna  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pandas", mod)
    return mod


# ---------------------------------------------------------------------------
# 1. __all__ exports & display-free subprocess check
# ---------------------------------------------------------------------------
def test_b21_api_exports_and_display_free_subprocess_import() -> None:
    expected = {"batch_process", "to_dataframe", "from_dataframe", "show_overlay"}
    assert expected.issubset(set(api.__all__))
    for name in expected:
        assert callable(getattr(api, name))

    env = os.environ.copy()
    env["PYTHONPATH"] = str(SRC_ROOT)
    probe = (
        "import sys; import numpy as np; from pyfiji import api; "
        "from pyfiji.ij1.roi import Roi; "
        "imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8)); "
        "api.show_overlay(imp, [Roi(1, 1, 3, 3)]); "
        "qt = [m for m in sys.modules if m.startswith('PySide6')]; "
        "assert not qt, f'Unexpected PySide6 imports: {qt}'"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout


# ---------------------------------------------------------------------------
# 2. batch_process
# ---------------------------------------------------------------------------
def test_batch_process_facade_executes_eval_and_script_across_folder(
    tmp_path: pathlib.Path,
) -> None:
    in_dir = tmp_path / "inputs"
    sub_dir = in_dir / "nested"
    out_dir = tmp_path / "outputs"
    sub_dir.mkdir(parents=True)

    a = np.full((6, 8), 10, dtype=np.uint8)
    b = np.full((6, 8), 20, dtype=np.uint8)
    tifffile.imwrite(str(in_dir / "img_a.tif"), a, photometric="minisblack")
    tifffile.imwrite(str(sub_dir / "img_b.tif"), b, photometric="minisblack")

    script_file = tmp_path / "process.py"
    script_file.write_text(
        "import numpy as np\n"
        "out_file = output_dir / f'{input_path.stem}.npy'\n"
        "np.save(str(out_file), api.to_numpy(imp) + 5)\n",
        encoding="utf-8",
    )

    # First check non-recursive with eval_code
    eval_summary = api.batch_process(
        in_dir,
        eval_code='print("title=" + getTitle());',
        pattern="*.tif",
        recursive=False,
    )
    assert eval_summary["total"] == 1
    assert eval_summary["succeeded"] == 1
    assert eval_summary["failed"] == 0
    assert "img_a.tif" in eval_summary["files"][0]["path"]
    assert any("title=img_a.tif" in line for line in eval_summary["files"][0]["logs"])

    # Now recursive with script_path + out_dir
    script_summary = api.batch_process(
        in_dir,
        script_path=script_file,
        pattern="*.tif*",
        recursive=True,
        out_dir=out_dir,
        virtual=False,
        continue_on_error=False,
    )
    assert script_summary["total"] == 2
    assert script_summary["succeeded"] == 2
    assert script_summary["failed"] == 0
    assert np.array_equal(np.load(str(out_dir / "img_a.npy")), a + 5)
    assert np.array_equal(np.load(str(out_dir / "img_b.npy")), b + 5)


# ---------------------------------------------------------------------------
# 3. to_dataframe & from_dataframe
# ---------------------------------------------------------------------------
def test_dataframe_missing_pandas_raises_actionable_import_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_import = builtins.__import__

    def _block_pandas(name: str, *args: Any, **kwargs: Any) -> Any:
        if name == "pandas" or name.startswith("pandas."):
            raise ImportError("No module named 'pandas'")
        return real_import(name, *args, **kwargs)

    monkeypatch.delitem(sys.modules, "pandas", raising=False)
    monkeypatch.setattr(builtins, "__import__", _block_pandas)

    rt = ResultsTable()
    with pytest.raises(ImportError, match="pip install pandas"):
        api.to_dataframe(rt)
    with pytest.raises(ImportError, match="pip install pandas"):
        api.from_dataframe(object())


def test_to_dataframe_and_from_dataframe_with_mock_pandas(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pd_mod = _install_mock_pandas(monkeypatch)

    rows = [
        {"Label": "cell_1", "Area": 120.0, "Mean": 45.5, "Group": "ctrl"},
        {"Label": "cell_2", "Area": 85.0, "Mean": float("nan"), "Group": "stim"},
    ]
    rt = api.dicts_to_results(rows, title="Measurements")

    df = api.to_dataframe(rt)
    assert list(df.columns) == ["Label", "Area", "Mean", "Group"]
    assert df["Label"] == ["cell_1", "cell_2"]
    assert df["Area"] == [120.0, 85.0]
    assert math.isnan(df["Mean"][1])
    assert df["Group"] == ["ctrl", "stim"]

    rt_back = api.from_dataframe(df, title="Restored")
    assert rt_back.title == "Restored"
    assert rt_back.size() == 2
    assert rt_back.get_label(0) == "cell_1"
    assert rt_back.get_label(1) == "cell_2"
    back_dicts = api.results_to_dicts(rt_back)
    assert back_dicts[0] == rows[0]
    assert back_dicts[1]["Label"] == "cell_2"
    assert back_dicts[1]["Area"] == 85.0
    assert math.isnan(back_dicts[1]["Mean"])  # type: ignore[arg-type]
    assert back_dicts[1]["Group"] == "stim"

    # Also support DataFrames with string index labels and no explicit "Label" column
    indexed_df = pd_mod.DataFrame(
        {"Area": [10.0, 20.0], "Tag": ["a", "b"]},
        index=["roi_1", "roi_2"],
    )
    rt_idx = api.from_dataframe(indexed_df, title="Indexed")
    assert rt_idx.get_label(0) == "roi_1"
    assert rt_idx.get_label(1) == "roi_2"
    assert api.results_to_dicts(rt_idx) == [
        {"Label": "roi_1", "Area": 10.0, "Tag": "a"},
        {"Label": "roi_2", "Area": 20.0, "Tag": "b"},
    ]

    # Empty table -> empty DataFrame
    empty_df = api.to_dataframe(ResultsTable())
    assert len(empty_df) == 0


def test_to_dataframe_and_from_dataframe_with_real_pandas_if_installed() -> None:
    pd = pytest.importorskip("pandas")

    rows = [
        {"Label": "s1", "Area": 10.5, "Condition": "wt"},
        {"Label": "s2", "Area": 22.0, "Condition": "ko"},
    ]
    rt = api.dicts_to_results(rows)
    df = api.to_dataframe(rt)
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["Label", "Area", "Condition"]
    assert df["Label"].tolist() == ["s1", "s2"]

    rt_back = api.from_dataframe(df, title="RealPandas")
    assert rt_back.title == "RealPandas"
    assert api.results_to_dicts(rt_back) == rows


# ---------------------------------------------------------------------------
# 4. show_overlay
# ---------------------------------------------------------------------------
def test_show_overlay_accepts_rois_and_labels_non_destructively() -> None:
    raw = np.arange(16 * 20, dtype=np.uint8).reshape(16, 20)
    snapshot = raw.copy()
    imp = api.from_numpy(raw, title="overlay_target")

    repaints: list[Any] = []
    imp.repaint_listener = lambda target: repaints.append(target)

    r1 = Roi(x=2, y=2, width=4, height=4, type=roi_module.RECTANGLE)
    r2 = Roi(x=10, y=6, width=5, height=5, type=roi_module.OVAL)

    returned = api.show_overlay(imp, [r1, None, r2], color=(0, 255, 128), stroke_width=2.5)
    assert returned is imp
    assert len(repaints) == 1
    assert imp.hide_overlay is False
    assert imp.overlay is not None and len(imp.overlay) == 2
    assert imp.overlay[0].stroke_color == (0, 255, 128)
    assert imp.overlay[0].stroke_width == pytest.approx(2.5)
    assert imp.overlay[1].stroke_color == (0, 255, 128)
    # Input ROIs and pixel data were not mutated
    assert r1.stroke_color is None
    assert r1.stroke_width == 0.0
    assert np.array_equal(api.to_numpy(imp), snapshot)

    # Append a 2D integer label image with clear=False
    labels = np.zeros((16, 20), dtype=np.int32)
    labels[1:4, 12:16] = 1
    labels[10:14, 2:6] = 2
    api.show_overlay(imp, labels, color=(255, 0, 0), stroke_width=1.5, clear=False)
    assert len(repaints) == 2
    assert len(imp.overlay) == 4
    assert imp.overlay[2].name == "label-1"
    assert imp.overlay[2].stroke_color == (255, 0, 0)
    assert imp.overlay[3].name == "label-2"

    # Replace existing overlay with clear=True
    r3 = Roi(x=0, y=0, width=3, height=3)
    api.show_overlay(imp, [r3], color=(255, 255, 0), stroke_width=1.0, clear=True)
    assert len(repaints) == 3
    assert len(imp.overlay) == 1
    assert imp.overlay[0].stroke_color == (255, 255, 0)
    assert imp.overlay[0].stroke_width == pytest.approx(1.0)
    assert np.array_equal(api.to_numpy(imp), snapshot)


def test_show_overlay_validation_errors() -> None:
    imp = api.from_numpy(np.zeros((8, 8), dtype=np.uint8))
    with pytest.raises(TypeError, match="ImagePlus"):
        api.show_overlay("not_an_image", [])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="3-tuple"):
        api.show_overlay(imp, [], color=(1, 2))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="stroke_width"):
        api.show_overlay(imp, [], stroke_width=-1.0)
    with pytest.raises(TypeError, match="Roi"):
        api.show_overlay(imp, ["bad_item"])
