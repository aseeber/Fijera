"""Pixel-centre containment and headless ImageJ 1.54p results for macro 174."""

import csv

import pytest

from benchmarks import macro_corpus as corpus
from pyfiji.ij1.interpreter import Interpreter
from pyfiji.ij1.roi import OVAL, Roi

SPEC = next(s for s in corpus.MACROS if s.id == "174_particle_tracking_intensity_timecourse")


def test_frame_four_tie_at_oval_boundary():
    oval = Roi(13, 14, 7, 7, type=OVAL)
    rect = Roi(13, 14, 7, 7)
    # Squared distances from (16,17) are 10 and 13. The squared radius is 12.25.
    assert oval.contains(19, 18)
    assert not oval.contains(19, 19)
    assert rect.contains(19, 18)
    assert rect.contains(19, 19)
    for roi in (oval, rect):
        assert not roi.contains(20, 17)
        assert not roi.contains(16, 21)


def test_even_ellipse_and_single_pixel():
    oval = Roi(0, 0, 6, 4, type=OVAL)  # centre (2.5, 1.5), radii (3, 2)
    assert oval.contains(0, 1)
    assert oval.contains(5, 2)
    assert oval.contains(1, 0)
    assert not oval.contains(0, 0)
    assert not oval.contains(5, 3)
    assert Roi(-1, -2, 1, 1, type=OVAL).contains(-1, -2)


@pytest.mark.parametrize(("width", "height"), [(0, 7), (7, 0), (-1, 7), (7, -1)])
def test_empty_oval(width, height):
    assert not Roi(0, 0, width, height, type=OVAL).contains(0, 0)


def _run_tracking(tmp_path, source):
    # n_pts is nSlices. Record the actual List size before either getResult call.
    find = 'run("Find Maxima...", "prominence=40 output=List");'
    source = source.replace(find, find + '\n    print("METRIC found_" + f + "=" + nResults);')
    with corpus.isolated_pyfiji_runtime():
        corpus.ensure_headless_pyfiji()
        SPEC.setup(tmp_path)
        corpus.reset_pyfiji_state()
        Interpreter().run(source.replace("{WORKDIR}", tmp_path.as_posix()))
        assert not corpus._MACRO_ERRORS
        return corpus.parse_metrics(corpus._LOG_CAPTURE)


def test_previous_oval_excludes_frame_four_representative(tmp_path):
    # Original loop through the first miss. Functions.java:1321-1322 aborts
    # getResult on an empty List, so keep the last oval on a miss.
    metrics = _run_tracking(tmp_path, '''
        setBatchMode(true);
        open("{WORKDIR}/track_174.tif");
        for (f = 1; f <= 4; f++) {
            selectWindow("track_174.tif");
            setSlice(f);
            run("Clear Results");
            run("Find Maxima...", "prominence=40 output=List");
            if (nResults > 0) {
                cx = getResult("X", 0);
                cy = getResult("Y", 0);
                makeOval(cx - 3, cy - 3, 7, 7);
                getStatistics(a, m);
            }
        }
        close("*");
    ''')
    assert [metrics[f"found_{f}"] for f in range(1, 5)] == ["1", "1", "1", "0"]


def test_macro_174_detections_and_trajectory(tmp_path):
    metrics = _run_tracking(tmp_path, SPEC.ijm)
    assert [metrics.pop(f"found_{f}") for f in range(1, 11)] == ["1"] * 10
    assert metrics == {
        "n_pts": "10", "dx_total": "20.000", "dy_total": "14.000",
        "i0": "105.919", "i9": "162.189", "csv_ok": "1",
    }
    # Headless IJ1 export with Select None before each search (Wave 5.4).
    with (tmp_path / "track_174.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        assert [(r["Frame"], r["X"], r["Y"], r["Mean"]) for r in rows] == [
            ("1", "12", "14", "105.919"),
            ("2", "14", "16", "111.081"),
            ("3", "16", "17", "118.108"),
            ("4", "19", "19", "123.216"),
            ("5", "21", "20", "131.541"),
            ("6", "23", "22", "136.757"),
            ("7", "25", "23", "144.514"),
            ("8", "27", "25", "148.730"),
            ("9", "30", "26", "156.784"),
            ("10", "32", "28", "162.189"),
        ]
