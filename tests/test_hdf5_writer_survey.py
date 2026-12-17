"""Offline tests for `tools/hdf5_writer_survey.findings` and `_render`: no h5py, no specimens."""
from __future__ import annotations

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import hdf5_writer_survey as survey

ROWS = [("dataset", "a", "order", "0"), ("container", "jhdf5", "bytes", "2552")]
ENV = {"h5py": "3.0", "rows": "2"}


def _committed(rows=ROWS, env=ENV):
    return survey._render(rows, env)


def _tags(bad):
    return [b.split(":", 1)[0] for b in bad]


def test_import_needs_no_h5py():
    assert not hasattr(survey, "h5py")
    assert not hasattr(survey, "KLASS")


def test_render_shapes():
    table, env = survey._render(ROWS, ENV)
    assert table == ("group\tsubject\tproperty\tvalue\n"
                     "dataset\ta\torder\t0\ncontainer\tjhdf5\tbytes\t2552\n")
    assert env == "key\tvalue\nh5py\t3.0\nrows\t2\n"


def test_clean(tmp_path):
    assert survey.findings(tmp_path, rows=ROWS, env=ENV, committed=_committed()) == []


def test_missing_specimens(tmp_path):
    bad = survey.findings(tmp_path / "nope", rows=ROWS, env=ENV, committed=_committed())
    assert _tags(bad) == ["missing-specimens"]


def test_table_drift(tmp_path):
    other = [*ROWS, ("dataset", "b", "order", "1")]
    bad = survey.findings(tmp_path, rows=ROWS, env=ENV, committed=_committed(other))
    assert _tags(bad) == ["table-drift"]


def test_env_drift(tmp_path):
    bad = survey.findings(tmp_path, rows=ROWS, env=ENV,
                          committed=_committed(env={"h5py": "4.0", "rows": "2"}))
    assert _tags(bad) == ["env-drift"]
