"""NRRD header, calibration and payload edge-case contracts (pure offline, no Qt)."""

from __future__ import annotations

import gzip
import io
import subprocess
import sys

import numpy as np
import pytest

from pyfiji.ext import readers


def _header(extra: str = "", *, sizes: str | None = "2 2", dim: str | None = "2", encoding: str = "raw") -> bytes:
    lines = ["NRRD0004", "type: uint8"]
    if dim is not None:
        lines.append(f"dimension: {dim}")
    if sizes is not None:
        lines.append(f"sizes: {sizes}")
    lines.append(f"encoding: {encoding}")
    if extra:
        lines.append(extra)
    return ("\n".join(lines) + "\n\n").encode()


def _write(tmp_path, header: bytes, payload: bytes = b"\x01\x02\x03\x04", name: str = "a.nrrd"):
    path = tmp_path / name
    path.write_bytes(header + payload)
    return path


def _meta(header: bytes) -> dict:
    return readers._parse_nrrd_header(io.BytesIO(header), "t.nrrd")


# ------------------------------------------------------------ quoted tokens


def test_quoted_space_units_keep_inner_spaces():
    assert readers._parse_nrrd_quoted_tokens('"micro meters" "mm" um') == ["micro meters", "mm", "um"]


def test_quoted_kinds_with_spaces_parse_without_error():
    meta = _meta(_header('kinds: "domain" "do main"'))
    assert meta["axes"] == ["Y", "X"]


def test_quoted_space_units_reach_header_meta():
    meta = _meta(_header('space units: "mm" "mm"'))
    assert meta["spatial_unit"] == "mm"


# ---------------------------------------------------------------- spacings


@pytest.mark.parametrize("tok", ["nan", "none", "inf", "-inf", "0", "-1.5", "0.0"])
def test_unusable_spacings_are_none_and_leave_default_calibration(tmp_path, tok):
    assert readers._parse_nrrd_spacings(f"{tok} {tok}") == [None, None]
    imp = readers.open_nrrd(_write(tmp_path, _header(f"spacings: {tok} {tok}")))
    cal = imp.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (1.0, 1.0, 1.0)


def test_valid_spacing_is_kept():
    assert readers._parse_nrrd_spacings("0.5 2") == [0.5, 2.0]


def test_non_numeric_spacing_raises():
    with pytest.raises(ValueError):
        readers._parse_nrrd_spacings("abc 1")


# -------------------------------------------------------- space directions


def test_space_directions_none_and_zero_norm_are_none(tmp_path):
    text = "none (0,0,0)"
    assert readers._parse_nrrd_space_directions(text) == [None, None]
    imp = readers.open_nrrd(_write(tmp_path, _header(f"space directions: {text}")))
    cal = imp.calibration
    assert (cal.pixel_width, cal.pixel_height, cal.pixel_depth) == (1.0, 1.0, 1.0)


def test_space_directions_norm_is_used():
    assert readers._parse_nrrd_space_directions("(3,4,0)") == [5.0]


def test_space_directions_non_numeric_component_raises():
    with pytest.raises(ValueError):
        readers._parse_nrrd_space_directions("(1,x,0)")


# ------------------------------------------------- missing / mismatched fields


def test_missing_sizes_raises():
    with pytest.raises(ValueError):
        _meta(_header(sizes=None))


def test_missing_dimension_raises():
    with pytest.raises(ValueError):
        _meta(_header(dim=None))


def test_dimension_sizes_mismatch_raises():
    with pytest.raises(ValueError):
        _meta(_header(sizes="2 2 2", dim="2"))


# ---------------------------------------------------------- short payloads


def test_short_raw_payload_raises(tmp_path):
    with pytest.raises(ValueError, match="truncated"):
        readers.open_nrrd(_write(tmp_path, _header(), b"\x01\x02"))


def test_gzip_with_too_few_decompressed_bytes_raises(tmp_path):
    path = _write(tmp_path, _header(encoding="gzip"), gzip.compress(b"\x01\x02"))
    with pytest.raises(ValueError, match="truncated"):
        readers.open_nrrd(path)


def test_corrupt_gzip_bytes_raise(tmp_path):
    path = _write(tmp_path, _header(encoding="gzip"), b"this is not gzip data at all")
    with pytest.raises((gzip.BadGzipFile, EOFError, OSError)):
        readers.open_nrrd(path)


# ------------------------------------------------------------ detached data


def test_detached_data_file_round_trip(tmp_path):
    (tmp_path / "pix.raw").write_bytes(bytes([1, 2, 3, 4]))
    path = tmp_path / "d.nrrd"
    path.write_bytes(_header("data file: pix.raw"))
    imp = readers.open_nrrd(path)
    assert (imp.width, imp.height) == (2, 2)
    assert np.asarray(imp.processor().pixels).reshape(-1).tolist() == [1, 2, 3, 4]


def test_missing_detached_data_file_raises(tmp_path):
    path = tmp_path / "d.nrrd"
    path.write_bytes(_header("data file: nope.raw"))
    with pytest.raises(FileNotFoundError):
        readers.open_nrrd(path)


@pytest.mark.parametrize(
    "df",
    [
        "../secret.raw",
        "..\\secret.raw",
        "/etc/passwd",
        "\\rooted.raw",
        "C:\\abs.raw",
        "C:drive_rel.raw",
        "\\\\server\\share\\x.raw",
    ],
)
def test_detached_data_file_escaping_header_dir_raises(tmp_path, df):
    (tmp_path / "secret.raw").write_bytes(bytes([1, 2, 3, 4]))
    (tmp_path / "rooted.raw").write_bytes(bytes([1, 2, 3, 4]))
    sub = tmp_path / "sub"
    sub.mkdir()
    path = sub / "d.nrrd"
    path.write_bytes(_header(f"data file: {df}"))
    with pytest.raises(ValueError):
        readers.open_nrrd(path)


def test_detached_data_file_in_subdir_round_trip(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "pix.raw").write_bytes(bytes([1, 2, 3, 4]))
    path = tmp_path / "d.nrrd"
    path.write_bytes(_header("data file: sub/pix.raw"))
    imp = readers.open_nrrd(path)
    assert np.asarray(imp.processor().pixels).reshape(-1).tolist() == [1, 2, 3, 4]


def test_no_qt_imported(tmp_path):
    # The shared pytest session may already hold PySide6 (conftest), so ask a fresh interpreter.
    path = _write(tmp_path, _header())
    code = (
        "import sys; from pyfiji.ext import readers; readers.open_nrrd(sys.argv[1]); "
        "sys.exit(1 if 'PySide6' in sys.modules else 0)"
    )
    assert subprocess.run([sys.executable, "-c", code, str(path)], check=False).returncode == 0
