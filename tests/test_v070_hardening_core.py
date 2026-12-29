"""Pure-offline, zero-Qt regression tests for v0.7.0 Release-Hardening Track 1.

Covers:
  1. Declarative `--pipeline` YAML block scalars (`|`, `|-`, `|+`, `>`, `>-`, `>+`,
     explicit indent, comments/blanks/tabs inside content) and strict unread-trailing-token
     rejection instead of silent step truncation (`src/pyfiji/ext/pipeline.py`).
  2. Live `src/ij/` runtime `TypeError` fixes: `ByteProcessor.outline()`,
     `ByteProcessor.skeletonize()` / `skeletonize(fg)`, and `IJ.open(path, n)` under
     `batch_mode=True` (`src/ij/process.py`, `src/ij/__init__.py`).
  3. Expanded `mypy` scope (`src/ij`, `src/pyfiji/__main__.py`) and `numpy` stub coverage
     in `pyproject.toml` and `.github/workflows/ci.yml`.
  4. Wheel verification for `pyfiji/ext/napari.yaml` and `[napari.manifest]` in
     `packaging/build_onefolder.py`.
"""
from __future__ import annotations

import importlib.util
import pathlib
import re
import zipfile
from typing import Any

import numpy as np
import pytest
import tifffile

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from ij import IJ, ImagePlus, Prefs, WindowManager
from ij.gui import Line
from ij.io import OpenDialog
from ij.measure import ResultsTable
from ij.process import ByteProcessor, ShortProcessor
from pyfiji import __main__ as cli
from pyfiji.ext import pipeline
from pyfiji.ij1 import (
    analyzer as _ij1_analyzer,
    byte_processor as _ij1_bp,
    ij as _ij1_ij,
    image_plus as _ij1_ip,
    image_processor as _ij1_iproc,
    lut as _ij1_lut,
    macro as _ij1_macro,
    window_manager as _ij1_wm,
)

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_build_onefolder():
    script_path = REPO_ROOT / "packaging" / "build_onefolder.py"
    spec = importlib.util.spec_from_file_location("_test_v070_build_onefolder", script_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_wheel(
    path: pathlib.Path,
    *,
    version: str = "0.7.0",
    omit: set[str] | None = None,
    entry_points: str | None = None,
) -> pathlib.Path:
    omit_set = omit or set()
    if entry_points is None:
        entry_points = (
            "[console_scripts]\n"
            "fijera = fijera.__main__:main\n"
            "pyfiji = pyfiji.__main__:main\n"
            "\n"
            "[napari.manifest]\n"
            "fijera = pyfiji.ext:napari.yaml\n"
        )
    entries = {
        "fijera/__init__.py": f'__version__ = "{version}"\n',
        "fijera/__main__.py": "def main(): return 0\n",
        "fijera/_alias.py": "",
        "pyfiji/__init__.py": f'__version__ = "{version}"\n',
        "pyfiji/__main__.py": "def main(): return 0\n",
        "pyfiji/api.py": "",
        "pyfiji/CITATION.cff": 'cff-version: 1.2.0\ntitle: "Fijera"\nversion: "0.7.0"\n',
        "pyfiji/ext/napari.yaml": "name: fijera\n",
        "ij/__init__.py": "",
        "pyfiji/licenses/NOTICE.md": "notices\n",
        "pyfiji/licenses/LGPL-3.0.txt": "lgpl\n",
        "pyfiji/licenses/GPL-3.0.txt": "gpl\n",
        "pyfiji/licenses/OFL-1.1.txt": "ofl\n",
        f"fijera-{version}.dist-info/METADATA": (
            f"Metadata-Version: 2.3\nName: fijera\nVersion: {version}\n"
            "Provides-Extra: codecs\n"
            "Requires-Dist: imagecodecs>=2024.12.30; extra == 'codecs'\n"
        ),
        f"fijera-{version}.dist-info/entry_points.txt": entry_points,
        f"fijera-{version}.dist-info/licenses/LICENSE": "MIT License\n",
    }
    with zipfile.ZipFile(path, "w") as zf:
        for name, content in entries.items():
            if name not in omit_set:
                zf.writestr(name, content)
    return path


@pytest.fixture(autouse=True)
def _reset_ij1_state() -> Any:
    saved_batch = _ij1_macro.batch_mode
    saved_show = _ij1_ip.show_listener
    saved_log = _ij1_ij.IJ.log_listener
    _ij1_macro.batch_mode = False
    _ij1_ip.show_listener = None
    _ij1_ij.IJ.log_listener = None
    _ij1_wm.WindowManager.reset()
    _ij1_analyzer.set_results_table(None)
    _ij1_ij.IJ.logs.clear()
    _ij1_ij.IJ.get_error_message()
    _ij1_macro.reset_abort()
    pipeline.clear_custom_steps()
    try:
        yield
    finally:
        pipeline.clear_custom_steps()
        _ij1_macro.batch_mode = saved_batch
        _ij1_ip.show_listener = saved_show
        _ij1_ij.IJ.log_listener = saved_log
        _ij1_wm.WindowManager.reset()
        _ij1_analyzer.set_results_table(None)
        _ij1_ij.IJ.logs.clear()
        _ij1_ij.IJ.get_error_message()
        _ij1_macro.reset_abort()


# ---------------------------------------------------------------------------
# 1. Pipeline YAML block scalars & unread trailing-token rejection
# ---------------------------------------------------------------------------


def test_yaml_literal_block_scalar_preserves_multiline_code_and_subsequent_steps(
    tmp_path: pathlib.Path,
) -> None:
    in_path = tmp_path / "in.tif"
    out_path = tmp_path / "out.tif"
    tifffile.imwrite(str(in_path), np.full((6, 6), 10, dtype=np.uint8), photometric="minisblack")

    yaml_text = (
        "version: 1\n"
        "name: multiline_macro_pipeline\n"
        "steps:\n"
        "  - id: load\n"
        "    op: open\n"
        f"    params:\n"
        f"      path: \"{in_path.as_posix()}\"\n"
        "  - id: process_macro\n"
        "    op: ij.macro\n"
        "    inputs:\n"
        "      image: ${load}\n"
        "    params:\n"
        "      code: |\n"
        "        // Add 5 then invert inside indented block\n"
        "        delta = 5;\n"
        "        if (delta > 0) {\n"
        '          run("Add...", "value=" + delta);\n'
        "        }\n"
        "  - id: final_invert\n"
        "    op: ij.run\n"
        "    inputs:\n"
        "      image: ${process_macro}\n"
        "    params:\n"
        "      command: Invert\n"
        "  - id: export\n"
        "    op: save\n"
        "    inputs:\n"
        "      image: ${final_invert}\n"
        f"    output: \"{out_path.as_posix()}\"\n"
    )
    yaml_path = tmp_path / "pipe.yaml"
    yaml_path.write_text(yaml_text, encoding="utf-8", newline="\n")

    spec = pipeline.load_pipeline(yaml_path)
    assert [s["id"] for s in spec["steps"]] == [
        "load",
        "process_macro",
        "final_invert",
        "export",
    ]
    expected_code = (
        "// Add 5 then invert inside indented block\n"
        "delta = 5;\n"
        "if (delta > 0) {\n"
        '  run("Add...", "value=" + delta);\n'
        "}\n"
    )
    assert spec["steps"][1]["params"]["code"] == expected_code

    # Run end-to-end through CLI `--pipeline`: (10 + 5) -> 15 -> Invert -> 240.
    rc = cli.main(["--no-prefs", "--pipeline", str(yaml_path), "--quiet"])
    assert rc == 0
    assert out_path.is_file()
    out_arr = tifffile.imread(str(out_path))
    assert out_arr.shape == (6, 6)
    assert int(out_arr[0, 0]) == 240


def test_yaml_block_scalar_chomping_literal_and_folded_modes() -> None:
    doc = (
        "lit_clip: |\n"
        "  alpha\n"
        "    beta\n"
        "\n"
        "  # hash preserved\n"
        "\n"
        "lit_strip: |- # inline header comment\n"
        "  one\n"
        "  two\n"
        "\n"
        "lit_keep: |+\n"
        "  keep1\n"
        "  keep2\n"
        "\n"
        "fold_clip: >\n"
        "  hello\n"
        "  world\n"
        "\n"
        "  para two\n"
        "    indented\n"
        "    line\n"
        "  tail\n"
        "fold_strip: >-\n"
        "  first\n"
        "  second\n"
        "fold_keep: >+\n"
        "  a\n"
        "  b\n"
        "\n"
        "explicit_ind: |2\n"
        "    leading two spaces\n"
        "  flush\n"
        "empty_clip: |\n"
        "empty_strip: |-\n"
        "empty_keep: |+\n"
        "\n"
        "quoted_pipe: \"|\"\n"
        "quoted_fold: '>'\n"
        "after: 42\n"
    )
    parsed = pipeline._load_yaml_subset(doc)
    assert parsed["lit_clip"] == "alpha\n  beta\n\n# hash preserved\n"
    assert parsed["lit_strip"] == "one\ntwo"
    assert parsed["lit_keep"] == "keep1\nkeep2\n\n"
    assert parsed["fold_clip"] == "hello world\npara two\n  indented\n  line\ntail\n"
    assert parsed["fold_strip"] == "first second"
    assert parsed["fold_keep"] == "a b\n\n"
    assert parsed["explicit_ind"] == "  leading two spaces\nflush\n"
    assert parsed["empty_clip"] == ""
    assert parsed["empty_strip"] == ""
    assert parsed["empty_keep"] == "\n"
    assert parsed["quoted_pipe"] == "|"
    assert parsed["quoted_fold"] == ">"
    assert parsed["after"] == 42


def test_yaml_block_scalars_in_sequences_and_tabs_inside_content() -> None:
    doc = (
        "scripts:\n"
        "  - |\n"
        "    line1\n"
        "    \tindented_tab\n"
        "  - >-\n"
        "    folded\n"
        "    item\n"
        "items:\n"
        "  - code: |-\n"
        "      x = 1;\n"
        "      y = 2;\n"
        "    id: first\n"
        "  - id: second\n"
        "    op: save\n"
    )
    parsed = pipeline._load_yaml_subset(doc)
    assert parsed["scripts"] == ["line1\n\tindented_tab\n", "folded item"]
    assert parsed["items"] == [
        {"code": "x = 1;\ny = 2;", "id": "first"},
        {"id": "second", "op": "save"},
    ]


@pytest.mark.parametrize(
    ("label", "bad_yaml"),
    [
        (
            "overindented_mapping_line_truncating_next_step",
            "steps:\n"
            "  - id: s1\n"
            "    op: ij.run\n"
            "    params:\n"
            "      command: Invert\n"
            "        stray_overindented: true\n"
            "  - id: s2\n"
            "    op: save\n",
        ),
        (
            "misindented_second_sequence_item",
            "steps:\n"
            "  - id: s1\n"
            "    op: ij.run\n"
            "   - id: s2\n"
            "     op: save\n",
        ),
        (
            "misindented_sibling_key_in_sequence_item",
            "steps:\n"
            "  - id: s1\n"
            "   op: ij.run\n"
            "  - id: s2\n"
            "    op: save\n",
        ),
        (
            "overindented_key_after_sequence_first_key",
            "steps:\n"
            "  - id: s1\n"
            "      overindented: 1\n"
            "    op: ij.run\n",
        ),
        (
            "dedented_stray_line_after_block_scalar",
            "params:\n"
            "  code: |\n"
            "    x = 1;\n"
            "   stray: 2\n",
        ),
        (
            "leading_blank_exceeds_block_indent",
            "code: |\n"
            "      \n"
            "  x = 1;\n",
        ),
    ],
)
def test_yaml_unread_trailing_or_misindented_tokens_raise_value_error(
    label: str, bad_yaml: str
) -> None:
    with pytest.raises(ValueError):
        pipeline._load_yaml_subset(bad_yaml)


def test_yaml_tab_in_indentation_after_block_scalar_still_raises() -> None:
    bad = "a: |\n  ok\n\tb: 1\n"
    with pytest.raises(ValueError, match="Tabs"):
        pipeline._load_yaml_subset(bad)


# ---------------------------------------------------------------------------
# 2. Live `src/ij/` runtime TypeError fixes
# ---------------------------------------------------------------------------


def test_ij_byte_processor_outline_normal_inverted_lut_and_roi() -> None:
    # White background (255), black object (0) for normal LUT.
    img = np.full((9, 9), 255, dtype=np.uint8)
    img[2:7, 2:7] = 0
    bp = ByteProcessor(9, 9, img.copy())
    bp.outline()
    expected = _ij1_bp.outline(img, False, None)
    assert np.array_equal(bp.toNumpy(), expected)
    # Interior (4, 4) cleared to background (255), boundary (2, 2) stays 0.
    assert int(bp.toNumpy()[4, 4]) == 255
    assert int(bp.toNumpy()[2, 2]) == 0

    # Inverted LUT: black background (0), white object (255).
    inv_img = np.zeros((9, 9), dtype=np.uint8)
    inv_img[2:7, 2:7] = 255
    inv_plane = _ij1_iproc.Plane(
        inv_img.copy(), _ij1_ip.GRAY8, palette=_ij1_lut.inverting().palette
    )
    bp_inv = ByteProcessor(inv_plane)
    assert bp_inv.isInvertedLut() is True
    bp_inv.outline()
    expected_inv = _ij1_bp.outline(inv_img, True, None)
    assert np.array_equal(bp_inv.toNumpy(), expected_inv)
    assert int(bp_inv.toNumpy()[4, 4]) == 0
    assert int(bp_inv.toNumpy()[2, 2]) == 255

    # ROI restricts outline to the selection.
    bp_roi = ByteProcessor(9, 9, img.copy())
    bp_roi.setRoi(0, 0, 5, 5)
    bp_roi.outline()
    expected_roi = _ij1_bp.outline(img, False, (0, 0, 5, 5))
    assert np.array_equal(bp_roi.toNumpy(), expected_roi)

    # Non-8-bit processor outline is a safe no-op.
    sp = ShortProcessor(4, 4)
    sp.outline()


def test_ij_byte_processor_skeletonize_default_inverted_lut_and_explicit_fg() -> None:
    # Normal LUT: black object (0) on white background (255).
    img = np.full((11, 11), 255, dtype=np.uint8)
    img[3:8, 2:9] = 0
    bp = ByteProcessor(11, 11, img.copy())
    bp.skeletonize()
    expected = _ij1_bp.skeletonize(img, 0)
    assert np.array_equal(bp.toNumpy(), expected)
    assert int((bp.toNumpy() == 0).sum()) < int((img == 0).sum())
    assert int((bp.toNumpy() == 0).sum()) > 0

    # Inverted LUT: white object (255) on black background (0).
    inv_img = np.zeros((11, 11), dtype=np.uint8)
    inv_img[3:8, 2:9] = 255
    inv_plane = _ij1_iproc.Plane(
        inv_img.copy(), _ij1_ip.GRAY8, palette=_ij1_lut.inverting().palette
    )
    bp_inv = ByteProcessor(inv_plane)
    assert bp_inv.isInvertedLut() is True
    bp_inv.skeletonize()
    expected_inv = _ij1_bp.skeletonize(inv_img, 255)
    assert np.array_equal(bp_inv.toNumpy(), expected_inv)

    # Explicit 1-arg overload `skeletonize(int foreground)`.
    bp_fg = ByteProcessor(11, 11, inv_img.copy())
    bp_fg.skeletonize(255)
    assert np.array_equal(bp_fg.toNumpy(), expected_inv)

    with pytest.raises(ValueError, match="foreground"):
        ByteProcessor(5, 5).skeletonize(128)


def test_ij_open_two_arg_slice_in_batch_mode_and_headless(tmp_path: pathlib.Path) -> None:
    stack = np.stack(
        [
            np.full((6, 8), 10, dtype=np.uint8),
            np.full((6, 8), 120, dtype=np.uint8),
            np.full((6, 8), 240, dtype=np.uint8),
        ],
        axis=0,
    )
    stack_path = tmp_path / "three_slices.tif"
    tifffile.imwrite(str(stack_path), stack, photometric="minisblack")

    # Under batch_mode=True (previously raised TypeError: open() takes 0-1 positional args).
    _ij1_macro.batch_mode = True
    imp_s2 = IJ.open(stack_path, 2)
    assert isinstance(imp_s2, ImagePlus)
    assert imp_s2.getNSlices() == 1
    assert int(imp_s2.getProcessor().toNumpy()[0, 0]) == 120
    cur = WindowManager.getCurrentImage()
    assert cur is not None
    assert int(cur.getProcessor().toNumpy()[0, 0]) == 120

    imp_s3 = IJ.open(stack_path, 3)
    assert imp_s3 is not None
    assert int(imp_s3.getProcessor().toNumpy()[0, 0]) == 240

    # 1-arg IJ.open under batch_mode=True still opens the full stack.
    imp_all = IJ.open(stack_path)
    assert imp_all is not None
    assert imp_all.getNSlices() == 3

    # Under batch_mode=False (headless), 2-arg IJ.open also opens slice 1 cleanly.
    _ij1_macro.batch_mode = False
    imp_s1 = IJ.open(stack_path, 1)
    assert imp_s1 is not None
    assert imp_s1.getNSlices() == 1
    assert int(imp_s1.getProcessor().toNumpy()[0, 0]) == 10


def test_ij_typed_edge_helpers_work_cleanly() -> None:
    line = Line(1.5, 2.5, 8.5, 6.5)
    assert line.getType() == line.LINE

    rt = ResultsTable()
    rt.incrementCounter()
    rt.addValue("Area", 12.0)
    rt.show(None)
    assert _ij1_analyzer.get_results_table().size() == 1

    assert OpenDialog.getDefaultDirectory() is None or isinstance(
        OpenDialog.getDefaultDirectory(), str
    )
    assert Prefs.getString("__v070_nonexistent_key__") is None
    assert Prefs.getString("__v070_nonexistent_key__", "fallback") == "fallback"

    bp = ByteProcessor(4, 4)
    bp.setMask(np.ones((4, 4), dtype=np.uint8))
    assert bp.getMask() is not None
    bp.setMask(None)
    assert bp.getMask() is None


# ---------------------------------------------------------------------------
# 3. Expanded CI mypy scope & numpy stub coverage
# ---------------------------------------------------------------------------


def test_pyproject_and_ci_mypy_include_ij_cli_and_numpy_stubs() -> None:
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    mypy_files = data["tool"]["mypy"]["files"]
    for required in (
        "src/fijera",
        "src/ij",
        "src/pyfiji/__main__.py",
        "src/pyfiji/api.py",
        "src/pyfiji/bench_core.py",
        "src/pyfiji/plugins.py",
    ):
        assert required in mypy_files, f"[tool.mypy] files missing {required!r}"
    assert not any("src/pyfiji/ext" in entry for entry in mypy_files), (
        "src/pyfiji/ext/ remains reserved for newcomer issue #693"
    )

    ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    match = re.search(r"^  typecheck:\n(.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)", ci_text, re.M | re.S)
    assert match is not None
    job = match.group(0)
    assert '"mypy>=1.11"' in job
    assert '"numpy>=1.24"' in job
    assert "--no-cache-dir" in job
    assert "python -m mypy --config-file pyproject.toml" in job


# ---------------------------------------------------------------------------
# 4. Wheel verification for `napari.yaml` & `[napari.manifest]`
# ---------------------------------------------------------------------------


def test_build_onefolder_verify_wheel_enforces_napari_manifest(tmp_path: pathlib.Path) -> None:
    mod = _load_build_onefolder()
    assert "pyfiji/ext/napari.yaml" in mod.REQUIRED_WHEEL_ENTRIES
    assert mod.REQUIRED_NAPARI_MANIFEST == {"fijera": "pyfiji.ext:napari.yaml"}

    ok_whl = _make_wheel(tmp_path / "ok.whl")
    assert mod.verify_wheel(ok_whl, expected_version="0.7.0") == []

    no_yaml = _make_wheel(tmp_path / "no_yaml.whl", omit={"pyfiji/ext/napari.yaml"})
    errs_yaml = mod.verify_wheel(no_yaml, expected_version="0.7.0")
    assert errs_yaml == ["wheel missing required entry: pyfiji/ext/napari.yaml"]

    no_section = _make_wheel(
        tmp_path / "no_napari_section.whl",
        entry_points="[console_scripts]\nfijera = fijera.__main__:main\npyfiji = pyfiji.__main__:main\n",
    )
    errs_sec = mod.verify_wheel(no_section, expected_version="0.7.0")
    assert len(errs_sec) == 1 and "[napari.manifest]" in errs_sec[0]

    missing_key = _make_wheel(
        tmp_path / "no_napari_key.whl",
        entry_points=(
            "[console_scripts]\nfijera = fijera.__main__:main\npyfiji = pyfiji.__main__:main\n"
            "[napari.manifest]\nother = pyfiji.ext:napari.yaml\n"
        ),
    )
    errs_key = mod.verify_wheel(missing_key, expected_version="0.7.0")
    assert len(errs_key) == 1 and "missing fijera = pyfiji.ext:napari.yaml" in errs_key[0]

    wrong_target = _make_wheel(
        tmp_path / "bad_napari_target.whl",
        entry_points=(
            "[console_scripts]\nfijera = fijera.__main__:main\npyfiji = pyfiji.__main__:main\n"
            "[napari.manifest]\nfijera = pyfiji.ext:wrong.yaml\n"
        ),
    )
    errs_tgt = mod.verify_wheel(wrong_target, expected_version="0.7.0")
    assert len(errs_tgt) == 1 and "pyfiji.ext:wrong.yaml" in errs_tgt[0]
