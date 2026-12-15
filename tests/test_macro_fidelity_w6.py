"""Headless ImageJ expectations for rotated line bounds and redirected errors."""

import pytest

from benchmarks import macro_corpus as corpus
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter


@pytest.fixture(autouse=True)
def _isolate_runtime():
    with corpus.isolated_pyfiji_runtime():
        yield


@pytest.mark.parametrize(("spec_id", "expected"), [
    ("73_overlay_rotate_and_transform", {"lx": 34, "ly": 10, "lw": 0, "lh": 40}),
    ("117_ij_redirect_error_messages_capture", {"has_redir": 0, "good_mean": 77}),
])
def test_corpus_matches_headless_imagej(spec_id, expected):
    spec = next(spec for spec in corpus.MACROS if spec.id == spec_id)
    result = corpus.run_single_macro(spec, measure_memory=False)
    assert result.passed, result.detail
    for key, value in expected.items():
        assert float(result.metrics[key]) == value


def test_converter_spec_107_uses_non_empty_conversions_options():
    # run("Conversions...", "") makes Macro.setOptions clear the options (Macro.java:99-100), so
    # IJ1 opens a modal dialog; " " is the macro-mode idiom for all checkboxes off.
    spec = next(spec for spec in corpus.MACROS if spec.id == "107_converter_float32_scaled_rgb_stack")
    assert 'run("Conversions...", "");' not in spec.ijm
    assert 'run("Conversions...", " ");' in spec.ijm
    result = corpus.run_single_macro(spec, measure_memory=False)
    assert result.passed, result.detail
    expected = {
        "sc_bd": 8, "sc_lo": 0, "sc_mid": 127, "sc_hi": 255,
        "un_lo": 100, "un_mid": 200, "un_hi": 255,
        "rgb_bd": 24, "rgb_sl": 1, "rr": 30, "gg": 90, "bb": 210,
    }
    assert {key: float(result.metrics[key]) for key in expected} == expected


def test_redirect_captures_missing_file_error(tmp_path):
    # Spec 117's ZIP has no local header and opens silently. A missing file raises an Opener error.
    corpus.ensure_headless_pyfiji()
    corpus.reset_pyfiji_state()
    missing = (tmp_path / "missing.tif").as_posix()
    prior_logs = list(IJ.logs)
    try:
        Interpreter().run(f'''
            setBatchMode(true);
            print("\\\\Clear");
            IJ.redirectErrorMessages();
            open("{missing}");
            logTxt = getInfo("log");
            hasRedir = (indexOf(logTxt, "Opener: File not found") >= 0);
            print("METRIC has_redir=" + hasRedir);
        ''')
        assert corpus._MACRO_ERRORS == []
        assert corpus.parse_metrics(corpus._LOG_CAPTURE)["has_redir"] == "1"
    finally:
        IJ.redirect_error_messages(False)
        IJ.logs[:] = prior_logs


def test_version_macro_matches_imagej_with_decoupled_version_check():
    # ver_ok checks for a plausible version string, not Fijera's 0.5.0, so 79 matches IJ1 exactly.
    spec = next(spec for spec in corpus.MACROS if spec.id == "79_string_format_checksum_ij_utils")
    result = corpus.run_single_macro(spec, measure_memory=False)
    assert result.passed, result.detail
    assert result.metrics["formatted"] == "Well_07_SNR=12.35"
    assert result.metrics["nb_tag"] == "QC_OK"
    assert float(result.metrics["rem"]) == 2
    assert float(result.metrics["v1"]) == 40
    assert float(result.metrics["ver_ok"]) == 1


def test_fijera_full_version_carries_package_version():
    from pyfiji import __version__

    corpus.ensure_headless_pyfiji()
    corpus.reset_pyfiji_state()
    Interpreter().run('''
        setBatchMode(true);
        print("\\\\Clear");
        print("METRIC full=" + IJ.getFullVersion());
    ''')
    assert corpus._MACRO_ERRORS == []
    full = corpus.parse_metrics(corpus._LOG_CAPTURE)["full"]
    assert __version__ in full
