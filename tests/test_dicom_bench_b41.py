"""Tests for Batch 41 (B41-6): LF/CRLF-invariant DICOM dictionary hash & `--check`."""
from __future__ import annotations

import hashlib
import os
import pathlib
import subprocess
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS_DIR = REPO_ROOT / "tools"
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import dicom_dictionary

EXPECTED_DICOM_DIGEST = "7bfc6fbdd701806662bb64d47c8cacad5294e9ffcb68d6a7c1983201a7e58f08"


def _subprocess_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join([str(REPO_ROOT / "src"), str(REPO_ROOT)])
    return env


def test_dicom_dictionary_check_subprocess_passes():
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "dicom_dictionary.py"), "--check"],
        capture_output=True,
        text=True,
        env=_subprocess_env(),
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "5126 entries, digest pinned, positional split sound" in proc.stdout


def test_dicom_dictionary_normalized_bytes_crlf_and_lf_match(tmp_path: pathlib.Path):
    assert dicom_dictionary.DIGEST == EXPECTED_DICOM_DIGEST

    lf_bytes = dicom_dictionary._normalized_bytes(dicom_dictionary.ASSET)
    assert b"\r\n" not in lf_bytes
    crlf_bytes = lf_bytes.replace(b"\n", b"\r\n")
    assert crlf_bytes != lf_bytes

    lf_path = tmp_path / "dicom_lf.txt"
    crlf_path = tmp_path / "dicom_crlf.txt"
    lf_path.write_bytes(lf_bytes)
    crlf_path.write_bytes(crlf_bytes)

    norm_lf = dicom_dictionary._normalized_bytes(lf_path)
    norm_crlf = dicom_dictionary._normalized_bytes(crlf_path)
    assert norm_lf == norm_crlf == lf_bytes

    assert hashlib.sha256(norm_lf).hexdigest() == EXPECTED_DICOM_DIGEST
    assert hashlib.sha256(norm_crlf).hexdigest() == EXPECTED_DICOM_DIGEST
    assert hashlib.sha256(crlf_bytes).hexdigest() != EXPECTED_DICOM_DIGEST
