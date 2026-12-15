"""`tools/dicom_dictionary.findings`: the real table is clean; one planted fault per tag."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import dicom_dictionary as dd

ROWS = dd.load()


def _tags(bad):
    return {b.split(":", 1)[0] for b in bad}


def test_real_table_is_clean():
    assert dd.findings() == []
    assert dd.findings(ROWS, dd.DIGEST, fresh=list(ROWS)) == []


def test_count():
    assert _tags(dd.findings(ROWS[:-1], dd.DIGEST)) == {"count"}


def test_shape():
    rows = list(ROWS)
    rows[0] = "short"
    assert _tags(dd.findings(rows, dd.DIGEST)) == {"shape"}


def test_key():
    rows = list(ROWS)
    rows[0] = "ZZZZZZZZ=" + rows[0][9:]
    assert _tags(dd.findings(rows, dd.DIGEST)) == {"key"}


def test_vr():
    rows = list(ROWS)
    rows[0] = rows[0][:9] + "ZZ" + rows[0][11:]
    assert _tags(dd.findings(rows, dd.DIGEST)) == {"vr"}


def test_dup():
    rows = list(ROWS)
    rows[1] = rows[0]
    assert _tags(dd.findings(rows, dd.DIGEST)) == {"dup"}


def test_digest():
    assert _tags(dd.findings(ROWS, "0" * 64)) == {"digest"}


def test_drift():
    fresh = list(ROWS)
    fresh[0] = fresh[0] + "x"
    assert _tags(dd.findings(ROWS, dd.DIGEST, fresh)) == {"drift"}


def test_problems_wraps_findings():
    assert dd.problems(ROWS) == []
