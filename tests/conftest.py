"""Test configuration.

Deliberately does NOT force QT_QPA_PLATFORM=offscreen, which was the obvious
first instinct. The offscreen QPA plugin ships no font database on Windows: a
request for "MS Sans Serif" 15 pt resolves to family '' at size -1, Qt
substitutes a much wider fallback, and the main window measures 976 px instead of
609. Every font-dependent measurement is therefore meaningless offscreen —
including the one ADR 0002's toolkit choice rests on.

So the Qt tests run on the native platform. Nothing is shown: widgets are
constructed but never `show()`n, so no window appears and the suite stays quiet.
Tests that need real font metrics guard on the font resolving and skip with a
reason if it does not — that is the `real_fonts` fixture below. It lives here
rather than in one test file because two now need it: the main window's 609 px and
the menu bar's item widths against Fiji's native bar.
"""
import contextlib
import threading

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QFontInfo                       # noqa: E402
from PySide6.QtWidgets import QApplication                # noqa: E402

from pyfiji.ij1 import fonts, menus                       # noqa: E402
from pyfiji.ui.fonts import ij_font                       # noqa: E402


@pytest.fixture(scope="session")
def app():
    return QApplication.instance() or QApplication([])


@contextlib.contextmanager
def lock_held_elsewhere(imp):
    """Hold `imp`'s lock on another thread for the body of the `with`.

    **Needed because ij1's lock is reentrant** (`ImagePlus.java:199-201`): a second
    `lock()` on the *same* thread increments a counter and returns True, so
    `imp.lock()` followed by running a command in the same test does not produce a
    refused lock — it produces a successful nested one, and the command converts.
    Two tests asserted a refusal that way before #32 made the distinction exist, and
    both were checking the right thing about a path that cannot reach it.
    """
    acquired, release = threading.Event(), threading.Event()

    def hold():
        assert imp.lock() is True
        acquired.set()
        release.wait(5)
        imp.unlock()

    t = threading.Thread(target=hold, daemon=True)
    t.start()
    assert acquired.wait(5), "the holding thread never took the lock"
    try:
        yield
    finally:
        release.set()
        t.join(5)


@pytest.fixture
def lock_elsewhere():
    """`lock_held_elsewhere` as a fixture, for tests that prefer injection."""
    return lock_held_elsewhere


# -- `File ▸ Open Samples`, shared by the two files that assert its rows ---------
# `test_bat_cochlea_volume.py` has the first row and `test_open_samples_rows.py` the
# other ten. Both need the same two things and neither may own them: a sample's bytes in
# the build tree, and the two process-wide globals `command_survey.precondition`
# installs. Both fixtures were written twice before #50 put them here.


@pytest.fixture(scope="session")
def cached_sample():
    """`label -> path`: one row's sample in the build tree, fetched if absent.

    **Fails by name, never skips** — the rule `test_cache_samples.py` sets out: a skip
    here is a green tick over a measurement nobody made. The fetch is
    `samples_survey.fetch` rather than `url_opener.cache_sample_images`, because the
    transcription has no existence check and would pull all 63.0 MiB to repair one file.

    Session-scoped and returning a callable rather than a value, because the two callers
    want different rows — eleven between them — and re-verifying a 9.2 MB digest once per
    test would dominate the suite's runtime.
    """
    import pathlib
    import sys

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import samples_survey as ss

    rows = {r["label"]: r for r in ss.read_digests()}

    def ensure(label):
        row = rows[label]
        ss.SAMPLES.mkdir(parents=True, exist_ok=True)
        path = ss.SAMPLES / row["file"]
        why = ss.matches(path, row)
        if why is None:
            return path
        try:
            path.write_bytes(ss.fetch(row["url"]))
        except Exception as e:                                     # noqa: BLE001
            pytest.fail(f"[{label}] {row['file']} is {why} and re-fetching "
                        f"{row['url']} failed: {type(e).__name__}: {e}. Run "
                        f"`python tools/samples_survey.py --fetch`")
        assert ss.matches(path, row) is None, f"{row['file']} is not the table's bytes"
        return path

    return ensure


@pytest.fixture
def sample_row_state():
    """The two globals `command_survey.precondition` installs, put back afterwards.

    `image_plus.show_listener` is **process-wide** and `precondition` sets it to a
    frame-arithmetic stand-in, so leaving it behind would give any later test that shows
    an image a window with no widget. `prefs.reset()` after, because `precondition` calls
    `load()` and a loaded table is not the state other files expect.

    **Not autouse here**, which is the whole reason it is a separate fixture: an autouse
    fixture in `conftest.py` runs for every test in the suite, and `prefs.reset()` after
    each of 1400 tests is a different suite. The two files that want it declare a
    one-line autouse fixture that requests this one.
    """
    from pyfiji.ij1 import image_plus, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.undo import NOTHING, Undo
    from pyfiji.ij1.window_manager import WindowManager

    saved_listener = image_plus.show_listener
    yield
    image_plus.show_listener = saved_listener
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    IJ.logs.clear()
    IJ.beeps = 0
    prefs.reset()


@pytest.fixture(scope="session")
def real_fonts(app):
    """Skip, loudly, when the platform cannot supply ij1's menu font.

    Without this the suite would quietly assert a fallback font's metrics and
    report a passing test that measured nothing.
    """
    f = ij_font(menus.menu_font_size())
    info = QFontInfo(f)
    if info.pixelSize() != menus.menu_font_size() or not info.family():
        pytest.skip(f"no font database: {fonts.UI_FONT_FAMILIES[0]} "
                    f"{menus.menu_font_size()}px resolved to "
                    f"{info.family()!r} at {info.pixelSize()}px")
    if info.family() not in fonts.UI_FONT_FAMILIES:
        pytest.skip(f"no metric-compatible face: resolved to {info.family()!r}")
    return f
