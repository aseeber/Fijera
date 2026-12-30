"""Test configuration.

Deliberately does NOT force QT_QPA_PLATFORM=offscreen, which was the obvious
first instinct. The offscreen QPA plugin ships no font database on Windows: a
request for "MS Sans Serif" 15 pt resolves to family '' at size -1, Qt
substitutes a much wider fallback, and the main window measures 976 px instead of
609. Every font-dependent measurement is therefore meaningless offscreen —
including the one ADR 0002's toolkit choice rests on.

So the Qt tests run on the native platform. Nothing is shown: widgets are
constructed but never `show()`n, so no window appears and the suite stays quiet.

**Where a reading DOES need a shown window, the instrument is outside this suite**
(#115). `tools/qt_origins.py` opens 609 real popups to check that
`Ij1Menu.showEvent`'s move survives Qt mapping the window, and it writes
`docs/wayfinder/qt-menu-origins.tsv`; `tests/test_qt_origins.py` then re-derives
the placement rules from each row's own recorded state. That keeps the rule above
— nothing here takes a mouse grab or paints on anybody's desktop — without
leaving the toolkit hop unmeasured. Re-taking it is one AFK command.
Tests that need real font metrics guard on the font resolving and skip with a
reason if it does not — that is the `real_fonts` fixture below. It lives here
rather than in one test file because two now need it: the main window's 609 px and
the menu bar's item widths against Fiji's native bar.
"""
import contextlib
import functools
import gc
import os
import pathlib
import re
import sys
import threading

import pytest

from pyfiji.ij1 import binary, executer, fonts, menus, prefs


def _qapplication_instance():
    """Return the live QApplication without importing PySide6 on headless/zero-Qt runs."""
    qt_widgets = sys.modules.get("PySide6.QtWidgets")
    if qt_widgets is None:
        return None
    return qt_widgets.QApplication.instance()

#: Tests in `tests/test_launch_provenance.py` that spawn `jjs` or `C:\Utility\Fiji.app`
#: executables. Skipped by default so a bare `pytest` cannot stall on an external JVM/Fiji
#: subprocess; opt in with `PYFIJI_LIVE_FIJI=1` or `-m fiji_live`.
_FIJI_LIVE_LAUNCH_PROVENANCE_TESTS = frozenset({
    "test_the_re_take_still_reproduces_every_technique_free_table",
    "test_the_parse_arm_re_takes_clean",
    "test_compare_names_a_row_the_committed_table_is_missing",
})


#: CI's fast tier is the explicit file list in this workflow step; `--tier1` reads it from
#: there, so the option and CI cannot drift apart.
_CI_WORKFLOW = pathlib.Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ci.yml"
_TIER1_STEP = "Run Tier-1 fast pytest suite"


@functools.lru_cache(maxsize=1)
def tier1_files() -> frozenset[str]:
    """The test files CI's Tier-1 step runs, read from `.github/workflows/ci.yml` itself."""
    text = _CI_WORKFLOW.read_text(encoding="utf-8")
    _, found, rest = text.partition(_TIER1_STEP)
    if not found:
        raise RuntimeError(f"{_CI_WORKFLOW} has no {_TIER1_STEP!r} step for --tier1 to read")
    step = rest.split("\n      - name:", 1)[0]
    return frozenset(re.findall(r"tests/(test_\w+\.py)", step))


def pytest_addoption(parser):
    parser.addoption(
        "--tier1",
        action="store_true",
        default=False,
        help="run only CI's fast tier: the test files listed in .github/workflows/ci.yml",
    )


def pytest_ignore_collect(collection_path, config):
    """With `--tier1`, skip every `test_*.py` file CI's fast tier does not list.

    Returns None rather than False otherwise, so pytest's own ignore rules still apply.
    """
    if not config.getoption("--tier1", default=False):
        return None
    path = pathlib.Path(collection_path)
    if path.suffix == ".py" and path.name.startswith("test_") and path.name not in tier1_files():
        return True
    return None


def pytest_configure(config):
    """Register project category markers without modifying `pyproject.toml`."""
    for marker_spec in (
        "slow: marks slow verification tests (deferred to Tier-2 batch-gate)",
        "fiji_live: marks tests that invoke jjs or C:\\Utility\\Fiji.app "
        "(skipped unless PYFIJI_LIVE_FIJI=1 or -m fiji_live)",
        "requires_ij1src: marks tests that read vendored ImageJ 1.54p Java source under build/ij1src/",
        "requires_fiji: marks tests that require a local Fiji installation at C:\\Utility\\Fiji.app",
        "tools: marks tests that exercise scripts or verification instruments under tools/",
        "qt: marks tests that instantiate PySide6 / Qt widgets or QApplication (run in the serial Qt shard)",
    ):
        config.addinivalue_line("markers", marker_spec)


def pytest_collection_modifyitems(config, items):
    """Mark and skip live-Fiji retake tests unless PYFIJI_LIVE_FIJI=1 or -m fiji_live."""
    markexpr = (config.getoption("-m", "") or "").strip()
    explicit_fiji_live = bool(re.search(r"(?<!not\s)\bfiji_live\b", markexpr))
    run_live_fiji = os.environ.get("PYFIJI_LIVE_FIJI") == "1" or explicit_fiji_live
    skip_live = pytest.mark.skip(
        reason="live Fiji / jjs test skipped by default; "
        "set PYFIJI_LIVE_FIJI=1 or pass -m fiji_live to run"
    )
    for item in items:
        item_path = str(getattr(item, "path", None) or getattr(item, "fspath", "")).replace("\\", "/")
        orig_name = getattr(item, "originalname", item.name)
        if item_path.endswith("tests/test_launch_provenance.py") and orig_name in _FIJI_LIVE_LAUNCH_PROVENANCE_TESTS:
            item.add_marker(pytest.mark.fiji_live)
        if not run_live_fiji and item.get_closest_marker("fiji_live") is not None:
            item.add_marker(skip_live)


@pytest.fixture(scope="session")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.command_thread import ensure_main_thread

    qapp = QApplication.instance() or QApplication([])
    assert ensure_main_thread(), (
        "the Marshal was already bound to another thread before `app` ran"
    )
    return qapp


def _flush_leaked_qt_widgets(qapp, *, clear_marshal: bool = False) -> None:
    """Clear leaked ij1/ui widget listeners and flush Qt widgets.

    ``MainWindow.__init__`` installs ~20 bound-method listeners onto ``pyfiji.ij1.*``
    module globals (``menus.update_menus_listener``, ``image_plus.show_listener``,
    ``channels.show_listener``, etc.) and holds cyclic ``MainWindow <-> ImageWindow``
    references. If those bound methods survive until CPython 3.10's final
    ``Py_FinalizeEx`` cyclic GC pass, dangling Shiboken ``QWidget`` wrappers can be
    finalized during late interpreter shutdown and abort on Linux ``offscreen`` with
    ``munmap_chunk(): invalid pointer`` (exit 134) after every test has passed.

    Run per test module (``clear_marshal=False``) because ``DeferredDelete`` over
    thousands of accumulated top-level widgets is quadratic: draining one module's
    windows at a time kept 120 ``MainWindow`` instances at 0.75 s instead of 20.9 s.
    The session's ``command_thread._marshal`` and the ``ui.*._connected_to`` guards
    (#61) survive that; only ``pytest_unconfigure`` (``clear_marshal=True``) tears
    them down.
    """
    try:
        import shiboken6
        _is_valid = shiboken6.isValid
    except ImportError:  # pragma: no cover - defensive fallback
        def _is_valid(_obj):
            return True

    # 1. Clear all module-level *_listener hooks in pyfiji.ij1.*, IJ class listeners
    #    (status/log/progress/beep bound to Marshal SignalInstances), and ui.* globals.
    marshals_to_delete = []
    if clear_marshal:
        ct_mod = sys.modules.get("pyfiji.ui.command_thread")
        if ct_mod is not None:
            m = getattr(ct_mod, "_marshal", None)
            if m is not None:
                marshals_to_delete.append(m)

    import inspect
    import types

    ij_mod = sys.modules.get("pyfiji.ij1.ij")
    if ij_mod is not None and hasattr(ij_mod, "IJ"):
        ij_cls = ij_mod.IJ
        for attr in list(vars(ij_cls)):
            if not attr.endswith("_listener") or attr.startswith(("add_", "remove_")):
                continue
            val = getattr(ij_cls, attr, None)
            if val is None or isinstance(val, (types.ModuleType, type)):
                continue
            try:
                setattr(ij_cls, attr, None)
            except Exception:
                pass

    ui_attrs = ("_parent", "_marshal", "_connected_to") if clear_marshal else ("_parent",)
    for mod_name, mod in list(sys.modules.items()):
        if mod is None:
            continue
        if mod_name.startswith("pyfiji.ij1."):
            for attr in list(vars(mod)):
                if (
                    not attr.endswith("_listener")
                    or attr.startswith(("add_", "remove_"))
                    or attr == "awt_listener"
                ):
                    continue
                val = getattr(mod, attr, None)
                if val is None or isinstance(val, (types.ModuleType, type)):
                    continue
                if inspect.isfunction(val) and getattr(val, "__module__", "").startswith(
                    "pyfiji.ij1."
                ):
                    continue
                try:
                    setattr(mod, attr, None)
                except Exception:
                    pass
        elif mod_name.startswith("pyfiji.ui."):
            for attr in ui_attrs:
                if hasattr(mod, attr):
                    try:
                        setattr(mod, attr, None)
                    except Exception:
                        pass

    wm_mod = sys.modules.get("pyfiji.ij1.window_manager")
    if wm_mod is not None and hasattr(wm_mod, "WindowManager"):
        try:
            wm_mod.WindowManager.reset()
        except Exception:
            pass

    menus_mod = sys.modules.get("pyfiji.ij1.menus")
    if menus_mod is not None and hasattr(menus_mod, "set_menu_bar_peer"):
        try:
            menus_mod.set_menu_bar_peer(None)
        except Exception:
            pass

    crash_mod = sys.modules.get("pyfiji.ui.crash_log")
    if crash_mod is not None and hasattr(crash_mod, "set_parent"):
        try:
            crash_mod.set_parent(None)
        except Exception:
            pass

    html_mod = sys.modules.get("pyfiji.ui.html_dialog")
    if html_mod is not None:
        if hasattr(html_mod, "_parent"):
            html_mod._parent = None
        active = getattr(html_mod, "_ACTIVE_DIALOGS", None)
        if isinstance(active, list):
            for dlg in list(active):
                try:
                    if _is_valid(dlg):
                        dlg.deleteLater()
                except RuntimeError:
                    pass
            active.clear()
    for _ui_mod_name in ("pyfiji.ui.channel_arranger", "pyfiji.ui.lut_editor"):
        _ui_mod = sys.modules.get(_ui_mod_name)
        if _ui_mod is not None and hasattr(_ui_mod, "_parent"):
            _ui_mod._parent = None

    clip_mod = sys.modules.get("pyfiji.ij1.clipboard")
    if clip_mod is not None:
        clip_mod.system_clipboard = None
        clip_mod._text_clipboard = None

    # 2. Detach QProxyStyle from child QMenus before deleting widgets, break
    #    MainWindow <-> ImageWindow <-> Canvas / Toolbar / DropFilter reference cycles,
    #    and schedule clean Qt deletion on unparented valid top-level widgets.
    from PySide6.QtCore import QEvent
    from PySide6.QtWidgets import QMenu

    for widget in list(qapp.topLevelWidgets()):
        try:
            if not _is_valid(widget):
                continue
            for menu in widget.findChildren(QMenu):
                if _is_valid(menu):
                    menu.setStyle(None)
            if hasattr(widget, "_popup") and widget._popup is not None and _is_valid(widget._popup):
                widget._popup.setStyle(None)
            if hasattr(widget, "image_windows") and isinstance(widget.image_windows, list):
                widget.image_windows.clear()
            if hasattr(widget, "app"):
                widget.app = None
            toolbar = getattr(widget, "toolbar", None)
            if toolbar is not None and hasattr(toolbar, "app_win"):
                toolbar.app_win = None
            drop_filter = getattr(widget, "drop_filter", None)
            if drop_filter is not None and hasattr(drop_filter, "main_window"):
                drop_filter.main_window = None
            sc_filter = getattr(widget, "_shortcut_filter", None)
            if sc_filter is not None and hasattr(sc_filter, "main_window"):
                sc_filter.main_window = None
            for attr in ("_qmenus", "_type_actions", "_retired_menu_styles",
                         "_plug_in_frames", "_shortcut_map"):
                container = getattr(widget, attr, None)
                if isinstance(container, (dict, list)):
                    container.clear()
            for attr in ("_popup", "_popup_parent", "command_finder", "_log_window"):
                if hasattr(widget, attr):
                    setattr(widget, attr, None)
            canvas = getattr(widget, "canvas", None)
            if canvas is not None:
                imp = getattr(canvas, "imp", None)
                if imp is not None and hasattr(imp, "repaint_listener"):
                    imp.repaint_listener = None
                if hasattr(canvas, "_qimg"):
                    canvas._qimg = None
                if hasattr(canvas, "_disp"):
                    canvas._disp = None
            if widget.parent() is None:
                widget.deleteLater()
        except RuntimeError:
            pass

    for m in marshals_to_delete:
        try:
            if _is_valid(m):
                m.deleteLater()
        except RuntimeError:
            pass
    marshals_to_delete.clear()

    # Drain two DeferredDelete turns BEFORE gc.collect() so cascading C++ destructions
    # (and their Qt signal disconnects) finish before cyclic Python wrappers are swept;
    # then re-check if any valid top-level widget was still awaiting post-GC deletion.
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    gc.collect()
    had_valid_before_post_gc = any(_is_valid(w) for w in qapp.topLevelWidgets())
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    if clear_marshal or had_valid_before_post_gc or any(_is_valid(w) for w in qapp.topLevelWidgets()):
        gc.collect()
        qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        qapp.processEvents()
    if clear_marshal and sys.platform.startswith("linux") and os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        qapp.quit()
        qapp.processEvents()
        if hasattr(qapp, "shutdown"):
            qapp.shutdown()


def _reset_module_ij1_slots() -> None:
    """Clear module-boundary IJ1 globals even on non-Qt modules with no Qt widgets.

    Module-scoped fixtures such as ``MainWindow`` (``test_awt_listener.py``),
    ``command_survey.precondition`` (``test_gif_writer.py``), and ``pfr_survey.build``
    (``test_plugin_filter_runner.py``) can install ``image_plus.show_listener``, leave
    images in ``WindowManager``, or flip ``options.debug_mode``. Running this at every
    module teardown (without importing any unloaded module or running ``gc.collect()``)
    guarantees those slots never cross into the next module in either serial or sharded
    runs.
    """
    ip_mod = sys.modules.get("pyfiji.ij1.image_plus")
    if ip_mod is not None and hasattr(ip_mod, "show_listener"):
        ip_mod.show_listener = None
    wm_mod = sys.modules.get("pyfiji.ij1.window_manager")
    if wm_mod is not None and hasattr(wm_mod, "WindowManager"):
        try:
            wm_mod.WindowManager.reset()
        except Exception:
            pass
    opt_mod = sys.modules.get("pyfiji.ij1.options")
    if opt_mod is not None and hasattr(opt_mod, "debug_mode"):
        opt_mod.debug_mode = False


@pytest.fixture(scope="module", autouse=True)
def _cleanup_module_qt_widgets():
    """Drain each module's leaked top-level widgets as it finishes, not all at exit.

    Free for a module that left no top-level widgets: no ``gc.collect()`` on non-Qt
    modules, and never imports ``PySide6`` on headless/zero-Qt runs.
    """
    yield
    _reset_module_ij1_slots()
    qapp = _qapplication_instance()
    if qapp is None or not qapp.topLevelWidgets():
        return
    _flush_leaked_qt_widgets(qapp, clear_marshal=False)


def pytest_unconfigure(config):
    """Flush every leaked widget and tear down the marshal before Py_FinalizeEx."""
    qapp = _qapplication_instance()
    if qapp is None:
        return
    _flush_leaked_qt_widgets(qapp, clear_marshal=True)


#: The one directory of the team's install this suite can write into, and the reason it can
#: is `URLOpener.cacheSampleImages`: its destination is `IJ.getDirectory("imagej")+"samples"`
#: (`URLOpener.java:156`), so whatever `prefs.imagej_dir` answers is where 63 MiB of stubbed
#: downloads land. Nothing else here derives a write path from the install at all.
_INSTALL_SAMPLES = pathlib.Path(r"C:\Utility\Fiji.app") / "samples"


def _samples_state():
    """`(files, bytes)` for the install's samples directory, or `None` when it is absent."""
    if not _INSTALL_SAMPLES.is_dir():
        return None
    sizes = [p.stat().st_size for p in _INSTALL_SAMPLES.iterdir()]
    return len(sizes), sum(sizes)


@pytest.fixture(scope="session", autouse=True)
def _the_install_is_left_as_it_was_found():
    """**Nothing in this suite may write into the team's Fiji**, and this is what says so.

    The module docstring's rule is that nothing here paints on anybody's desktop;
    [#236](https://github.com/aseeber/PyFiji/issues/236) found the same rule needed one
    more clause, by breaking it. `tests/test_cache_samples.py` points
    `IJ.getDirectory("imagej")` at a `tmp_path` by patching `prefs._imagej_dir` — which is
    **rung 2** of `prefs.imagej_dir`'s four. That was sufficient while every test in the
    file built the bare tree, because `Menus.getImageJPath()` was `None` and rung 1
    declined. The moment its fixture built a `MainWindow` against the install, rung 1
    answered first and six tests wrote their stubbed downloads into
    `C:\\Utility\\Fiji.app\\samples`: 36 files of one byte each, over 63 MiB of somebody
    else's sample images.

    **Every one of those six tests failed, and not one of them failed because of the
    damage.** They failed on `tmp_path/samples` not existing — an assertion about where the
    files *should* be, which says nothing about where they went. `tools/interlaunch.py
    --check` is what named it, hours later, because it pins that directory's byte total as
    a channel's fixed point. So the signal existed and was three tools away from the test
    that caused it, which is exactly the distance this fixture removes.

    Session-scoped and comparing only a count and a total: two `iterdir`s per session, and
    the failure message carries the repair rather than only the diagnosis.

    **Verified by planting, and the plant deliberately does not live here.** A test that
    damaged the install to prove this fires would be the thing the fixture forbids, so the
    planting fixture is a pytest plugin under `build/` loaded with `-p`; with a stray file
    written mid-session the run exits 1 reporting `(36, 66067704)` became `(37, 66067704)`.
    A plant written *before* pytest starts proves nothing — the session's own `before`
    picks it up — which is how the first attempt at this measured nothing at all.
    """
    before = _samples_state()
    yield
    after = _samples_state()
    assert after == before, (
        f"the suite changed {_INSTALL_SAMPLES}: {before} became {after}. That is the "
        f"team's Fiji, not this repo's — something derived a write path from "
        f"`prefs.imagej_dir()` while it pointed at the install. Repair it with "
        f"`python tools/samples_survey.py --fetch` and copy `build/samples` over it; "
        f"every file is digest-checked in `docs/wayfinder/sample-digests.tsv`.")


@pytest.fixture(scope="session", autouse=True)
def _pyfiji_preferences_go_to_a_temporary_directory(tmp_path_factory):
    """**No test may write under the real home directory**, and this is what says so.

    [ADR 0022](../docs/adr/0022-what-pyfiji-writes.md) section 4, which is
    [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 verbatim. `prefs.save` writes
    `~/PyFiji/PyFiji_Prefs.txt` in the application; here it writes into a `tmp_path`, and
    the redirect is set once for the whole session rather than per test so that a test
    which forgets cannot fall through to the user's own directory.

    **`prefs.reset()` deliberately does not clear it.** That is the asymmetry that makes
    this safe: several hundred tests call `reset`, and a reset that restored the real home
    would re-arm the hazard in the middle of the session with nothing to notice.
    `prefs.set_pyfiji_prefs_dir`'s docstring is the other end.

    Session-scoped and sibling to `_the_install_is_left_as_it_was_found` above for the same
    reason that one gives: the failure mode is a write going somewhere nobody is looking,
    and the only cheap defence is to make the destination impossible rather than to check
    it afterwards. `tests/test_prefs.py` asserts the redirect is in force, which is the
    check this fixture cannot do for itself.
    """
    from pyfiji.ij1 import prefs

    prefs.set_pyfiji_prefs_dir(tmp_path_factory.mktemp("pyfiji-prefs"))
    yield
    prefs.set_pyfiji_prefs_dir(None)


@pytest.fixture(autouse=True)
def _no_preferences_file_survives_a_test():
    """The written file is a module-level slot on disk, and this is its `reset`.

    The session fixture above decides *where*; this decides *how long*. `prefs.save` runs
    from `imagej.run`, so any test that drives `File ▸ Quit` leaves a complete preferences
    file behind — and `prefs.load` layers PyFiji's file over ij1's (ADR 0022 section 2), so
    the next test to load the fixture would read the previous test's quit. That is the
    same shape `open_dialog.reset` and `WindowManager.reset` exist for, one level out: a
    slot that outlives a test is a way for one test to decide another's outcome, and here
    the slot happens to be a file.

    An `unlink` rather than a fresh directory per test, because `tmp_path` in an autouse
    fixture would make one directory for every test in the suite to hold at most one file.
    """
    from pyfiji.ij1 import prefs

    prefs.pyfiji_prefs_path().unlink(missing_ok=True)
    yield
    prefs.pyfiji_prefs_path().unlink(missing_ok=True)


_QT_SESSION_FIXTURES = frozenset({"app", "qapp", "qtbot", "real_fonts"})


@pytest.fixture(scope="session", autouse=True)
def _marshal_on_the_main_thread(request):
    """Build the `Marshal` on the main thread, before any test's worker can.

    A `QObject` takes its thread affinity from whoever constructs it, and
    `command_thread.marshal()` is lazy — so the first *use* decides. A worker that reached
    `IJ.showStatus` before any main window existed would bind it, and every **backwards**
    seam would then break silently: `dialog`, `show_image` and `file_dialog` all emit and
    wait on a `threading.Event`, and a cross-thread emit to an object on a finished thread
    is queued to an event loop that never runs. Not an error — `Event.wait()` forever.

    **What this fixture does NOT do**, stated because the first version of this docstring
    claimed it: it did **not** fix #61's hang. That hang was a boolean connection guard in
    `ui/open_dialog.install` going stale when `test_command_marshal.py` reset
    `command_thread._marshal` — a different mechanism with the same symptom, fixed in that
    module by remembering the object. The affinity hazard here is real and demonstrable
    (a worker's first `marshal()` call does bind it), and this fixture forecloses it; the
    two are separate, and asserting the second cannot check the first.

    Nor is it a complete guarantee: `test_command_marshal.py` rebinds by resetting the
    global, and what makes *that* safe is that its own fixture runs on the main thread.
    A session fixture cannot promise more than "the first binding was right".

    #61 met the hang as `test_a_tiff_opens_through_the_dialog` passing alone and stalling
    the suite at 57%. `faulthandler.dump_traceback_later(60, file=..., exit=True)` is what
    found it, and is worth remembering: a hang has a stack, and the stack named the line.

    On headless/zero-Qt sessions (including installs without `PySide6`), skip binding so
    zero-Qt tests run with full `conftest.py` IJ1/prefs isolation without importing Qt.
    """
    needs_qt = "PySide6" in sys.modules or any(
        (_QT_SESSION_FIXTURES & set(getattr(item, "fixturenames", ())))
        or item.get_closest_marker("qt") is not None
        for item in getattr(request.session, "items", ())
    )
    if not needs_qt:
        return
    try:
        from pyfiji.ui.command_thread import ensure_main_thread
    except ImportError:
        return

    assert ensure_main_thread(), (
        "the Marshal was already bound to another thread before the session fixture ran — "
        "something imported-and-used it at collection time, and every backwards seam "
        "(dialog, show_image, file_dialog) will now hang rather than fail")


#: `executer.COMMANDS` as `_register_builtins` left it at import — the third piece of
#: process-wide state `_fresh_menu_bar` restores, and the last to be noticed (#71). Taken
#: at module scope rather than inside the fixture so it is the *pristine* registry and not
#: whatever the previous test left behind.
_PRISTINE_COMMANDS = dict(executer.COMMANDS)

#: `executer.DERIVED_FROM` as `_register_builtins` left it, and it is restored **with**
#: `_PRISTINE_COMMANDS` because the two are one piece of state
#: ([#151](https://github.com/aseeber/PyFiji/issues/151)). The record says which table entry
#: each of the loop's own answers was derived from, so a copy of it that outlived the registry
#: it describes would claim rows the registry no longer holds — and the invariant *"every
#: recorded label is one this loop answered"* would stop being sayable, which is how this was
#: found. That invariant read *"every recorded label is a live refusal"* until
#: [#181](https://github.com/aseeber/PyFiji/issues/181) gave the loop a branch that makes a
#: row run; see `executer.DERIVED_FROM` on why the rename is the finding.
_PRISTINE_DERIVED_FROM = dict(executer.DERIVED_FROM)


@pytest.fixture(autouse=True)
def _fresh_menu_bar():
    """Drop the built menu bar after every test — PyFiji's own, and process-wide state.

    `menus.menu_bar()` builds lazily and caches, which is `Menus.getCommands`' own
    `if (pluginsTable==null) IJ.init()` (`Menus.java:1342-1343`). A JVM gets a fresh set of
    statics per launch; a pytest process does not, so a test that built a window against an
    install through `tests/fiji_rows.build` — or one that pointed `--ijpath` somewhere —
    would otherwise hand the next test a tree it never asked for. `prefs.reset` clears the
    same state for the same reason and is not enough on its own: only two test modules
    call it.

    **This fixture is what makes a per-test `MainWindow` build affordable at all**
    ([#236](https://github.com/aseeber/PyFiji/issues/236)): three modules now build one
    against `C:\\Utility\\Fiji.app` rather than replaying its rows, and each build costs
    about a quarter of a second because everything it leaves behind is dropped here.

    **And the ImageJ directory goes with it, as of
    [#71](https://github.com/aseeber/PyFiji/issues/71)**, which is this docstring's own
    *"not enough on its own"* becoming a failure rather than a caution. `MainWindow`'s menu
    build now asks `menus.get_plugins()` whether there is an install, because Fiji's legacy
    bridge ships inside one — so a module that left `prefs` pointing at an install handed
    every later module's window 100-odd rows it never asked for. `test_ij_path.py` sets the
    synthetic fixture install and does not reset; `test_open_samples.py` builds a window
    five tests later and saw `Adelsons Squares` registered as a script row.

    So the two resets belong together: what the tree is built *from* is as much
    process-wide state as the tree itself, and leaving one of them to individual modules is
    what made this reachable. Five tests in two files, found by the full suite after every
    module passed alone.

    After rather than before, so a test that wants to inspect the tree it built still can.
    """
    yield
    # **And the live bar's peer**, [#515](https://github.com/aseeber/PyFiji/issues/515),
    # which is the same argument as the tree's and one step worse: `menus._menu_bar_peer`
    # is a reference to the `MainWindow` the test built, so leaving it set would let the
    # *next* test's `menus.install_plugin` reach a window nothing else can see — and under
    # `pytest-qt`'s teardown that window's C++ half may already be gone. Before
    # `reset_menu_bar` rather than after, so the peer is dropped while the bar it was
    # installed over still exists.
    menus.set_menu_bar_peer(None)
    menus.reset_menu_bar()
    # **And the popup, which `reset_menu_bar` used to clear and must not**
    # ([#529](https://github.com/aseeber/PyFiji/issues/529)). `Help ▸ Refresh Menus` calls
    # that function — it is `addMenuBar`'s `:99-107` — and `Menus.popup` is not in that
    # block: ij1 keeps the object across a rebuild and `MacroInstaller.installPopupMenu`
    # refills it, which its own `if (popup==null) return` is what makes true. So the two
    # resets came apart and this is the half that models a fresh JVM rather than ij1's
    # statement, which is why it is spelled here and not there.
    menus.reset_popup_menu()
    prefs.reset()
    # **And `ij.plugin.filter.Binary`'s three statics**, which is the same argument in the
    # one place a *command's own* fields have it. `iterations`, `count` and `medianRadius`
    # are Java statics, so `Process ▸ Binary ▸ Options...` setting *Iterations* to 4 decides
    # every later `Erode` in the process — and two of the three have no preferences file to
    # fall back to, so `prefs.reset()` above cannot reach them. `binary.reset_statics` is
    # what a fresh JVM's class initialiser would do; called from here rather than from
    # inside `prefs.reset` so that `prefs` does not import a command module.
    binary.reset_statics()
    # **And the command registry**, which is the same argument a third time.
    # `executer.register_menu_rows` is callable more than once and `MainWindow`'s menu
    # build calls it, so a test that built a window against an install left 103 refusals
    # in a dictionary the next test reads as PyFiji's own coverage — 42 `File ▸ Open
    # Samples` rows where there are 37, and 477 registered commands where there are 422.
    executer.COMMANDS.clear()
    executer.COMMANDS.update(_PRISTINE_COMMANDS)
    # **And the record of what each of the loop's answers was read from**, #151's addition and the
    # same argument a fourth time: `DERIVED_FROM` is what lets a second `register_menu_rows`
    # follow an entry a mechanism retargeted, so a copy left pointing at an install's table
    # describes a registry this fixture has just thrown away.
    executer.DERIVED_FROM.clear()
    executer.DERIVED_FROM.update(_PRISTINE_DERIVED_FROM)


#: The `pyfiji.ij1` modules the consolidated `_no_leaked_ij1_state` fixture resets, imported
#: **lazily and once** by `_ij1_state_modules`. Not at the top of this file: the fixtures this
#: replaces each imported inside their own body, so collection and import order stay what they
#: were, and nothing is imported until the first test asks. Cached because nineteen fixtures
#: repeating `from pyfiji.ij1 import ...` on every one of ~18,600 tests was measurable.
_IJ1_STATE_MODULES = None


def _ij1_state_modules():
    """The modules `_no_leaked_ij1_state` touches, as a namespace; imported on first call."""
    global _IJ1_STATE_MODULES
    if _IJ1_STATE_MODULES is None:
        import types

        # Imported in the order the nineteen separate fixtures ran their setup (alphabetical).
        from pyfiji.ij1 import (
            clipboard,
            color_picker,
            color_thresholder,
            command_finder,
            control_panel,
            directory_chooser,
            editor,
            fitter,
            function_finder,
            functions,
            generic_dialog,
            gui,
            html_dialog,
            image_plus,
            image_window,
            imagej,
            macro,
            open_dialog,
            overlay_commands,
            plot_window,
            printer,
            roi,
            roi_manager,
            save_dialog,
            screen_grabber,
            sync_windows,
            text_window,
            toolbar,
            yes_no_cancel_dialog,
        )
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.interpreter import Interpreter

        _IJ1_STATE_MODULES = types.SimpleNamespace(
            imagej=imagej, clipboard=clipboard, color_picker=color_picker,
            color_thresholder=color_thresholder, command_finder=command_finder,
            control_panel=control_panel, directory_chooser=directory_chooser,
            editor=editor, fitter=fitter, function_finder=function_finder,
            functions=functions, generic_dialog=generic_dialog, gui=gui,
            html_dialog=html_dialog, image_plus=image_plus, image_window=image_window,
            macro=macro, open_dialog=open_dialog, overlay_commands=overlay_commands,
            plot_window=plot_window, printer=printer, roi=roi, roi_manager=roi_manager,
            save_dialog=save_dialog, screen_grabber=screen_grabber,
            sync_windows=sync_windows, text_window=text_window, toolbar=toolbar,
            yes_no_cancel_dialog=yes_no_cancel_dialog, IJ=IJ, Interpreter=Interpreter,
        )
    return _IJ1_STATE_MODULES


# What follows is nineteen `_no_leaked_*` autouse fixtures folded into one
# (`_no_leaked_ij1_state`, below): the setup plan showed 22 function-scoped autouse
# fixtures running on every test, and these nineteen are pure state resets that nothing
# requests by name. Each is now a *step*, `_undo_<name>(m, saved)`, keeping its own
# docstring, which is the record of why that door exists. `_UNDO_STEPS` lists them in the
# reverse of the old setup order, which is the order pytest tore the separate fixtures down.
# Docstrings below still say "fixture" and name each other by their old `_no_leaked_*` names.


def _undo_toolbar(m, saved):
    """Shut `ij.gui.Toolbar`'s door after every test
    ([#539](https://github.com/aseeber/PyFiji/issues/539)).

    **The quietest member of this family and the only one whose leak paints no window.**
    `toolbar.repaint_listener` is `Toolbar.getInstance()`'s far end, and the thing that comes
    through it is a rectangle rather than a dialog — so a leaked one does not open anything on
    anybody's desktop. What it does instead is ask a `QWidget` belonging to a dead `MainWindow`
    to repaint, from whatever thread the next test's `Edit ▸ Options ▸ Roi Defaults...` runs
    on, which is the same Qt rule broken in a way nothing in the suite can see.

    The *readable* failure is the other direction and it is why this exists: `repaint_tool`'s
    null arm (`Toolbar.java:1071`) is ij1's own `--headless` behaviour and PyFiji's
    *no-`MainWindow`* behaviour, and a test asserting that a row paints nothing would pass or
    fail on whether an earlier module had built a window. ADR 0018 §3's rule — nothing
    reachable by test order — applied to a listener whose two states are *silently does
    nothing* and *silently does something*.

    There is no static beside it, which is the one way this door is simpler than the seven
    `_no_leaked_*` fixtures above: ij1's `Toolbar.instance` **is** the component, so the
    listener is both halves at once, where `color_picker` and `roi_manager` each need a door
    *and* a static reset.
    """

    m.toolbar.repaint_listener = None


def _undo_text_window(m, saved):
    """Shut `ij.text.TextWindow`'s door after every test
    ([#483](https://github.com/aseeber/PyFiji/issues/483)).

    `_no_leaked_finder_door`'s first hazard exactly, one seam over and **worse in reach**:
    `text_window.show_listener` is the door five menu labels and `ResultsTable.show` come
    through, so any module that builds a `MainWindow` leaves it installed for every test after
    it, and the first one to run `Plugins ▸ Shortcuts ▸ List Shortcuts` would open a real Qt
    window on somebody's desktop off a command thread.

    #482's own note is why this is written in the same commit as the window rather than after
    the first suite-wide failure: *"if you build anything modal, add its door there in the same
    commit"*. This one is not modal, which makes it quieter and not safer — a leaked chooser
    hangs the suite where a leaked window merely paints.

    **There is a static to clear beside it as of
    [#493](https://github.com/aseeber/PyFiji/issues/493)**, and this paragraph used to say
    there was not. `TextWindow` still has no `instance` field — ij1 builds a new one per call
    and `CommandLister.showList:83` drops the local on the next line — but `IJ.textPanel`
    (`IJ.java:64`) is a process-wide handle on the *Results* window's panel, written by
    `IJ.showResults` and nulled by `TextWindow.close:318`. A test that shows a table and does
    not close its window leaves `IJ.is_results_window()` true for every test after it, and the
    next `show("Results")` would append into a panel whose window is gone from the registry.

    So the door and the field are shut together, and in that order: the listener first, because
    `IJ.get_text_panel` reads it to decide whether there is an application at all.

    **There are two doors as of [#528](https://github.com/aseeber/PyFiji/issues/528)**, and
    the second is worse than the first in exactly the way this docstring measures doors by:
    `file_show_listener` is the fourth constructor's, `File ▸ Import ▸ Text File... ` is the
    one label that comes through it, and the window it opens **reads a file off the disk**
    before it paints. A leaked window paints; a leaked file door paints *and* reads whatever
    the last `path=` option pointed at.
    """

    m.text_window.show_listener = None
    m.text_window.file_show_listener = None
    m.IJ.set_text_panel(None)


def _undo_sync_windows(m, saved):
    """Shut `ij.plugin.frame.SyncWindows`' door after every test
    ([#547](https://github.com/aseeber/PyFiji/issues/547)).

    `_no_leaked_roi_manager_door`'s two hazards one row down the same submenu, and a **third
    this family has not had before**:

    * `show_listener` is the door `Analyze ▸ Tools ▸ Synchronize Windows` comes through. A
      leaked one opens a real Qt window off a command thread, which is this family's standing
      reason.
    * `instance` is `SyncWindows.java:81`'s static, and it is read from outside the row:
      `ui/stack_window.StackWindow._sync_windows` asks `get_instance()` on **every selector
      drag in the application**, exactly as `StackWindow.java:150` does. So a leaked instance
      does not merely make this row quiet — it makes every later test that moves a slice
      broadcast into a window that is gone, and `get_image_from_vector` would be walking a
      stale `vwins` while it did.
    * `location` is `:82`'s second static and is the new one. It is a `java.awt.Point` rather
      than a preference (`ij1/sync_windows.py` carries the reading), so a test that closed a
      window would pin every later window of this class to wherever that one was —
      `tests/test_frame_commands.py:62-66` named the same hazard for `channels.location`, and
      this is the first time a `_no_leaked_*` fixture has had to clear one.

    Written in the same commit as the window, which is #482's rule. The door first and the
    statics after, which is `_no_leaked_text_window_door`'s order and its reason: nothing
    should be able to open a window between the statements.

    The two listener registries this window subscribes to (`:111-112`) are **not** cleared
    here: `_no_leaked_event_listeners` below already empties both, and a second clearer would
    make the first one's failure invisible.
    """

    m.sync_windows.show_listener = None
    m.sync_windows.instance = None
    m.sync_windows.location = None


def _undo_screen(m, saved):
    """Shut the **screen**'s process-wide door after every test
    ([#599](https://github.com/aseeber/PyFiji/issues/599)).

    `_no_leaked_dialog_door`'s caution again, and this is the one seam where what leaks is not
    a hang or a dialog but a **photograph of the operator's desktop**. Any module that builds a
    `MainWindow` leaves `ij1/screen_grabber.robot` pointing at `ui/screen_grabber._Robot` and
    `gui.screen_bounds_listener` pointing at the window; the next test that drives
    `Plugins ▸ Utilities ▸ Capture Screen` — `tests/test_menus.py` walks the menu, and any
    later sweep over `BUILT_LABELS` reaches all three — would then grab 2560x1440 of whatever
    is on screen and put it in an `ImagePlus`.

    `docs/agents/measuring.md` keeps the screen behind the `desktop` lock and
    `tests/test_screen_grabber_rows.py` asserts that no test in this tree reads it. Neither of
    those is a mechanism; this fixture is. With both globals `None`, `new_robot` and
    `gui.screen_bounds` refuse by name and say which installer has not run, which is a test
    failure a reader can act on.

    After rather than before, like the fixtures around it, so a test that installed a recorder
    can still inspect what it captured.
    """

    m.screen_grabber.robot = None
    m.screen_grabber.reset()
    m.gui.screen_bounds_listener = None


def _undo_roi_manager(m, saved):
    """Shut `ij.plugin.frame.RoiManager`'s door after every test
    ([#537](https://github.com/aseeber/PyFiji/issues/537)).

    `_no_leaked_color_picker_door`'s two hazards one seam over, and the **static half is the
    one that bites** where in every earlier door it was the quiet one:

    * `show_listener` is the door three menu labels come through —
      `Analyze ▸ Tools ▸ ROI Manager...` and the two `Image ▸ Overlay` rows, which reach it by
      way of `OverlayCommands.to_roi_manager`'s `new RoiManager()`. A leaked one opens a real
      Qt window off a command thread, which is this family's standing reason.
    * `instance` is `RoiManager.java:43`'s static, and **three rows of this tree fork on it**:
      `RoiManager.run` raises an existing window and returns (`:89-92`), `From ROI Manager`'s
      whole committed cell is the arm `getInstance2()==null` takes, and `To ROI Manager`
      builds a manager only when it is null. So a test that opened one and did not close it
      would flip `command-effects.tsv:239`'s cell for every test after it — a leaked static
      that changes a *reference comparison* rather than merely making a row quiet, which is
      one worse than `_no_leaked_finder_door`'s `frame` and `color_picker.instance`.
    * `error_message` goes with it (`:73`), through `roi_manager.reset_statics`, which is
      `binary.reset_statics`' arrangement: a Java static is per-JVM and a pytest process is
      not.

    Written in the same commit as the window, which is #482's rule and the one the four
    fixtures above it were each written *after* a suite-wide failure rather than before one.
    The door first and the statics after, which is `_no_leaked_text_window_door`'s order and
    its reason: nothing should be able to open a window between the two statements.
    """

    m.roi_manager.show_listener = None
    m.roi_manager.reset_statics()


def _undo_printer(m, saved):
    """Shut `ij.plugin.filter.Printer`'s door after every test (Batch 22, `#651`).

    `MainWindow.__init__` installs `ui/printer_qt.install(self)` onto
    `ij1/printer.print_listener`; clearing it (and resetting printer statics) after every test
    ensures no subsequent test running `File > Print...` can reach `QPrintDialog.exec()`.
    """

    m.printer.print_listener = None
    m.printer.reset()


def _undo_interpreter_statics(m, saved):
    """Clear `Interpreter.instance`, `batchMode` and the two image lists after every test
    ([#612](https://github.com/aseeber/PyFiji/issues/612)).

    **The leak is ij1's own and the fixture exists because this suite is headless.**
    `Interpreter.run(String,String):103-104` turns batch mode on when
    `IJ.getInstance()==null`, and `finishUp:2069` only turns it off for a macro that is
    *not* a called one — so every `IJ.runMacroFile` on a JVM with no ImageJ window leaves
    the flag set, in 1.54p exactly as here. In the application that path never runs,
    because `ui/main_window` installs `image_plus.show_listener` and the test at `:103` is
    false. In this suite it runs on every row whose click reaches a macro: `Invert LUTs`
    is one, and after it `ImagePlus.show` takes the batch arm for the rest of the session
    and leaves `win` null.

    **It had no observable until #612** and that is the finding rather than the fixture.
    `ij1/interpreter.py` carried a second `batchMode` of its own from #578 to #612, so the
    write went to a field `ImagePlus.show` does not read; unifying the two for
    `setBatchMode`'s sake is what made an eight-ticket-old leak start failing tests. The
    tests it failed were `test_measure_stack_reproduces_its_committed_cell_on_both_specimens`,
    two files over from anything the landing touched.

    The two lists go with the flag because `setBatchMode(false)` drops them in the same
    statement (`Interpreter.java:2184-2185`); leaving them would let the next test's
    `WindowManager.getImageCount` count images that are gone.

    **`instance` is the fourth and it leaks for a reason that is this port's and not
    ij1's.** `Interpreter.getInstance()` is the static every ij1 class reads to ask *is a
    macro running*, and `IJ.isMacro()` is `macroRunning || getInstance()!=null` — a
    predicate #612 completed, because `ij1/interpreter.py` has existed since #578 and the
    second disjunct had been hard-coded false. `finishUp` clears it, and a
    `NotTranscribed` propagating out of `run_program` skips `finishUp`, which ij1 has no
    equivalent of: ij1's own `error` path clears it and this port's refusal does not. So a
    test that drives a macro into an unbuilt built-in leaves `IJ.isMacro()` answering true
    for the rest of the session, and the tests that notice are the ones with an
    `IJ.isMacro` conjunct in them — `tests/test_xy_coordinates.py`'s legacy fork was the
    one that did, seven cases of it, in a file nothing in #612 touched.

    Nothing resets them *before* a test, which is this family's arrangement and its
    reason — see `_no_leaked_event_listeners` above.
    """

    m.macro.batch_mode = False
    m.macro.temp_show_mode = False
    m.Interpreter.instance = None
    m.Interpreter.imageTable = None
    m.Interpreter.imageActivations = None


def _undo_fitter(m, saved):
    """Shut `ij.plugin.frame.Fitter`'s door after every test
    ([#588](https://github.com/aseeber/PyFiji/issues/588)).

    **The one member of this family with no `instance` static to clear**, which is the whole
    of what makes this row different from the two above it: `Fitter.java:36-39` declares `cf`,
    `fitType` and `equation` and no singleton, so there is no handle a later test could find
    a leaked window through. That makes the *door* the only hazard — and a worse one than
    usual, because `Fitter.run` has no guard above it, so a leaked listener opens a real Qt
    window on **every** click of the row rather than on the first.

    The three statics go through `fitter.reset_statics` for `binary.reset_statics`' reason,
    and one of them is read from outside any window: `applyFunction:175` forks on `cf==null`,
    so a test that fitted and did not reset would make the *"No function available"* arm
    unreachable for every test after it — the same shape as `roi_manager.instance` flipping a
    reference comparison, one row down the same submenu.

    The door first and the statics after, `_no_leaked_text_window_door`'s order and its
    reason: nothing should be able to open a window between the two statements.
    """

    m.fitter.show_listener = None
    m.fitter.reset_statics()


def _undo_finder(m, saved):
    """Shut `command_finder`'s two process-wide doors after every test.

    The same caution as `_no_leaked_dialog_door`'s, applied to the seam
    [#321](https://github.com/aseeber/PyFiji/issues/321) added for
    `Plugins ▸ Utilities ▸ Find Commands...`. Both globals leak in a way that is worse than a
    stale value:

    * `show_listener` is the door. A module that built a `MainWindow` leaves it installed, so a
      later test running that row would open a **real Qt window** off a command thread — which
      is `_no_leaked_dialog_door`'s own failure, one seam over.
    * `frame` is `CommandFinder`'s static, and a stale one is the *silent* half: `run` raises an
      existing finder and returns (`CommandFinder.java:441-442`), so a leaked non-`None` frame
      makes the row do nothing at all in a later test — and a row that does nothing is exactly
      what ADR 0018 §3 refuses to have, so it must not be reachable by test order either.

    After rather than before, like the two fixtures above, so a test that installed a listener
    can still inspect what it captured.
    """

    m.command_finder.show_listener = None
    m.command_finder.frame = None


def _undo_file_chooser(m, saved):
    """Shut the **file** choosers' two process-wide doors after every test.

    `_no_leaked_dialog_door`'s caution — `CONTEXT.md`'s fifty-eighth — applied to the two
    seams `ui/open_dialog.install` and `ui/save_dialog.install` fill, and it is here because
    [#482](https://github.com/aseeber/PyFiji/issues/482) collected the debt in the way that
    caution predicts: **the suite stopped at 24% and never finished.**

    The mechanism is `_no_leaked_dialog_door`'s exactly, one seam over. Any module that
    builds a `MainWindow` leaves `ij1/save_dialog.show_listener` pointing at
    `ui/save_dialog._show`, and the first later test to call a no-argument `FileSaver` arm —
    `tests/test_file_saver.py` has one and expects a **refusal** — emits on the `Marshal`
    instead and waits on a `threading.Event` while a real `QFileDialog.getSaveFileName` sits
    on somebody's screen. Alone the module passes; in the suite it hangs, which is the
    failure mode that caution exists to forbid.

    **Both doors, though only one has bitten.** `open_dialog`'s is the same shape and has
    been safe only because no test drives `File ▸ Open...` after a window exists —
    `tests/test_menu_marks.py` names that row as residue it deliberately does not click. A
    guard that relied on the suite continuing not to would be the kind of luck this fixture
    replaces.

    **Three doors as of [#561](https://github.com/aseeber/PyFiji/issues/561)**, and the third
    is the one with the most ways to be reached: `ij1/directory_chooser.show_listener` is
    behind `IJ.getDirectory`'s `else` arm, so **any** title outside `ij1/ij.py`'s fourteen
    opens it — from `Process ▸ Batch ▸ Measure...`'s first statement, from either folder
    button of `Convert...`, and from anything a later row passes an unrecognised title. That
    is a wider mouth than either of the two above, both of which need a named command. Left
    `None`, `DirectoryChooser._choose` refuses by name and says which installer has not run.

    With the doors `None`, all three classes refuse by name, which is a test failure a reader
    can act on. After rather than before, like the fixtures around it, so a test that
    installed a listener can still inspect what it captured.
    """

    m.open_dialog.show_listener = None
    m.open_dialog.open_multiple_listener = None
    m.save_dialog.show_listener = None
    m.directory_chooser.reset()
    m.open_dialog.set_default_directory(saved["default_dir"])


def _undo_event_listeners(m, saved):
    """Empty ij1's four listener registries after every test
    ([#538](https://github.com/aseeber/PyFiji/issues/538)).

    **The same hazard as the door fixtures above and a different shape**, which is why
    it is its own fixture and not a line in one of them. A door is one slot: leaving it
    installed lets a later test open a window. A registry is a *list*, and leaving an entry in
    it lets a later test be **narrated** — `Plugins ▸ Utilities ▸ Monitor Events...` subscribes
    one object to all four, and from then on every `ImagePlus.show`, every `flush`, every
    rename, every selection change and **every command any later test runs** appends a line to
    `IJ.logs`. Several tests in this suite assert `IJ.logs` by index or by length.

    So this one is not a desktop hazard, it is an ordering hazard, and it is the **second**
    fixture here whose failure mode is a *wrong assertion* rather than a hung suite.
    `_no_leaked_toolbar_door` directly above is the first, and it got there the opposite way:
    its leak paints no window because the thing on the far side of the door is a rectangle.
    This one's leak paints no window because the thing on the far side is a **log line**.
    The doors in this family exist to stop a window opening; the last two exist to stop a
    later test reading a different answer, and that is a different fixture family wearing the
    same name. **`_no_leaked_sync_windows_door` directly above is the first entry that is
    both** — its `show_listener` opens a window and its `instance` is read by every selector
    drag in the application, so a leak there narrates later tests the way a leaked registry
    entry does. The four are
    cleared rather than reset to a fresh object for `ij1/image_plus.clipboard`'s reason:
    `image_plus._listeners` and `roi._listeners` are module globals that other modules read
    through the module, so rebinding the name here would leave a live caller holding the old
    list. `IJ.event_listeners` is an attribute of the one `Ij` instance and is cleared the
    same way, for symmetry rather than necessity.

    Nothing resets them *before* a test, which is the whole family's arrangement and its
    reason: a test that subscribes should be able to look at what it registered.
    """

    m.IJ.event_listeners.clear()
    executer._command_listeners.clear()
    m.image_plus._listeners.clear()
    m.roi._listeners.clear()


def _undo_editor(m, saved):
    """Shut `ij.plugin.frame.Editor`'s door after every test
    ([#495](https://github.com/aseeber/PyFiji/issues/495)).

    `_no_leaked_text_window_door`'s hazard one seam over, and with a **wider** reach than that
    one had when it was written: `editor.show_listener` is the door seven menu labels come
    through — six rows of `ij.plugin.NewPlugin` and `Plugins ▸ Macros ▸ Edit...` — so any
    module that builds a `MainWindow` leaves it installed for every test after it, and the
    first one to run `Plugins ▸ New ▸ JavaScript` would open a real Qt window on somebody's
    desktop off a command thread.

    **Nine statics go with it**, which is more than either earlier door had to clear.
    `editor.reset()` is the one call: `_instance` is the most recently activated editor,
    `_n_windows`/`_xoffset`/`_yoffset` are the cascade `positionWindow` walks and a test that
    opens two editors leaves the next test's first one ten pixels along, and `_default_dir` is
    what `ij1/compiler.open:251` writes on every successful pick — so a test that drives
    `Edit...` would otherwise seed the *next* test's chooser.

    The door first and the statics after, which is `_no_leaked_text_window_door`'s order and
    its reason: nothing should be able to open a window between the two statements.
    """

    m.editor.show_listener = None
    m.editor.reset()


def _undo_drawing_colours(m, saved):
    """Put `Toolbar`'s two colours and two values back after every test
    ([#612](https://github.com/aseeber/PyFiji/issues/612)).

    **They were constants until #612 and they are statics now.**
    `toolbar.FOREGROUND_COLOR` and `BACKGROUND_COLOR` are read once out of `IJ_Prefs.txt`
    at import, and nothing could write them, so nothing had to put them back; the macro
    built-ins `setForegroundColor(r,g,b)` and `setBackgroundColor(r,g,b)` opened
    `Toolbar.setForegroundColor`/`setBackgroundColor` and with them the first door in this
    port that changes what `Edit ▸ Fill`, `Edit ▸ Clear` and every `drawString` without an
    explicit colour use.

    The failure it prevents was real and was four tests away from its cause:
    `macro-reference.tsv`'s `builtin:setbg_triple` case is `setBackgroundColor(4,5,6)`,
    and after `--compare` ran it, `tests/test_clipboard.py`'s `Edit ▸ Cut` filled with
    `(4,5,6)` on both specimens. A module-level constant that becomes writable is the same
    hazard as a leaked registry entry — see `_no_leaked_event_listeners` — with the leak
    one import away rather than one list away.

    Saved on the way **in** rather than reset to a literal, because the right value is the
    one `IJ_Prefs.txt` gave this session and a test that sets a preference should keep it.
    """

    (m.toolbar.FOREGROUND_COLOR, m.toolbar.BACKGROUND_COLOR,
    m.toolbar.FOREGROUND_VALUE, m.toolbar.BACKGROUND_VALUE) = saved["colours"]


def _undo_dialog(m, saved):
    """Shut the **modal dialogs'** three process-wide doors after every test.

    **`CONTEXT.md`'s fifty-eighth caution prescribed this fixture and #93 is what needed it.**
    That caution says a suite whose subject can open a modal dialog needs an autouse fixture
    clearing the door, *so a leak raises instead of blocking* — because the failure mode must
    never be "the suite never finishes". It was written for `ij1/generic_dialog`'s own guard and
    the fixture was never added, and `File ▸ New ▸ Image...` collected the debt: with the row
    built, `test_undo.py`'s enumeration of `Commands`' unbuilt arms drove `Commands.run("new")`
    into `NewImage.openImage`, `ui/generic_dialog`'s show listener was still installed by an
    earlier module, and a **real Qt modal dialog** opened. The suite died two files later with
    `Windows fatal exception: code 0x8001010d`.
    </br>
    Both globals go, and for different reasons. `show_listener` is the door itself — with it
    `None`, `show_dialog` raises a `RuntimeError` naming both ways to install one, which is a
    test failure a reader can act on. `measurer` is the layout's text measurer, and a module
    that installed a crude stand-in would otherwise leave a *later* geometry assertion reading
    7 px per character.

    After rather than before, like `_fresh_menu_bar`, so a test that installed a listener can
    still inspect what it captured.

    **Three globals as of [#620](https://github.com/aseeber/PyFiji/issues/620)**, and the
    third is the one this caution is most exactly about. `ij.gui.YesNoCancelDialog` has
    **no** escape: `GenericDialog.showDialog` disposes without showing under macro options
    (`GenericDialog.java:1509-1512`) and `IJ.showMessage` prints to the console with no
    application (`IJ.java:816-817`), so either of those two can leak and still finish.
    This one cannot — its three buttons *are* its return value — so a leaked listener is a
    real modal window and a `wait()` that only a person can end. Left `None`, the
    constructor raises a `RuntimeError` naming both ways to install one, which is a test
    failure a reader can act on.

    `ij1/ij.setup_dialog`'s stack arm reaches it, which is why this matters beyond the one
    row that names the class: **every** `PlugInFilter` clicked on a stack ends there.
    """

    m.generic_dialog.show_listener = None
    m.generic_dialog.measurer = None
    m.yes_no_cancel_dialog.show_listener = None


def _undo_control_panel(m, saved):
    """Shut `ControlPanel`'s `TreePanel` door after every test
    ([#631](https://github.com/aseeber/PyFiji/issues/631)).

    `_no_leaked_text_window_door`'s hazard one seam over, with a **narrower reach and a
    longer reach-through**: one label comes through `control_panel.show_listener`, and the
    window it opens can open more windows of its own class — a branch dragged out of the tree
    is a second `TreePanel` through the same door. So a leak here is the first on this list
    that could paint more than one window off one click.

    There is no static to clear beside it. `ControlPanel` keeps its registry of panels on the
    **instance** (`ControlPanel.java:33`) and `IJ.runPlugIn` builds one per click, which is
    why two clicks leave two windows (`docs/wayfinder/window-census.order.tsv:7-8`) and why
    there is nothing process-wide for a test to leave behind.
    """

    m.control_panel.show_listener = None


def _undo_color_picker(m, saved):
    """Shut `ij.plugin.frame.ColorPicker`'s door after every test
    ([#499](https://github.com/aseeber/PyFiji/issues/499)).

    `_no_leaked_editor_door`'s hazard one seam over and with the **narrowest** reach of the
    four — one menu label, `Image ▸ Color ▸ Color Picker...` — but the same two failures, and
    they are the two this family exists for:

    * `show_listener` is the door. Any module that builds a `MainWindow` leaves it installed
      for every test after it, and the first one to run that row would open a real Qt dialog on
      somebody's desktop off a command thread.
    * `instance` is `ColorPicker.java:19`'s static and is the **silent** half. `run` raises an
      existing picker and returns (`:26-29`), so a leaked non-`None` instance makes the row do
      nothing at all in a later test — `_no_leaked_finder_door`'s `frame` exactly, and what
      ADR 0018 §3 refuses to have reachable by test order.

    Written in the same commit as the window, which is #482's rule and the reason the three
    fixtures above it were each written after a suite-wide failure rather than before one. The
    door first and the static after, which is `_no_leaked_text_window_door`'s order and its
    reason: nothing should be able to open a window between the two statements.
    """

    m.color_picker.show_listener = None
    m.color_picker.instance = None


def _undo_clipboard(m, saved):
    """Shut `ij.plugin.Clipboard`'s system-clipboard door after every test (Batch 34).

    `ui/clipboard.install()` installs a `_Board()` bound to `command_thread.marshal()` onto
    `ij1/clipboard.system_clipboard`; resetting `system_clipboard` and `_text_clipboard` after
    every test ensures no stale `_Board()` survives when `test_command_marshal.py` resets
    `command_thread._marshal`.
    """

    m.clipboard.system_clipboard = None
    m.clipboard._text_clipboard = None


def _undo_b35_state(m, saved):
    """Reset lightweight Batch 35/36/37 session slots and IJ status-bar protection around every test."""

    m.color_thresholder.instance = None
    m.color_thresholder.show_listener = None
    for _mod_name, _attr in (
        ("pyfiji.ij1.channel_arranger", "show_listener"),
        ("pyfiji.ij1.lut_editor", "show_listener"),
        ("pyfiji.ij1.text", "available_font_families_listener"),
        ("pyfiji.ij1.macro_runner", "python_runner_listener"),
    ):
        _mod = sys.modules.get(_mod_name)
        if _mod is not None and hasattr(_mod, _attr):
            setattr(_mod, _attr, None)
    reg = getattr(m.IJ, "_plugin_registry", None)
    if isinstance(reg, dict):
        reg.clear()
    m.IJ.protect_status_bar(False)
    m.html_dialog.reset()
    m.image_window.clear_next_location()
    m.functions.reset_session_options()
    m.functions.caps_lock_listener = None
    m.plot_window.show_listener = None
    m.plot_window.copy_text_listener = None
    m.function_finder.show_listener = None
    m.overlay_commands.default_roi = m.roi.Roi(0, 0, 1, 1)
    m.overlay_commands.default_roi.set_position(1)
    m.roi.set_color(saved["roi_color"])
    # Restore `image_plus.show_listener` to its pre-test value (preserving module-scoped
    # `MainWindow` fixtures such as `test_awt_listener.py::main` while cleaning up any
    # per-test `cs.precondition()` / `pfr_survey.install_show()` mutation), and reset
    # `WindowManager` and `options.debug_mode` without forcing extra module imports.
    m.image_plus.show_listener = saved["show_listener"]
    wm_mod = sys.modules.get("pyfiji.ij1.window_manager")
    if wm_mod is not None and hasattr(wm_mod, "WindowManager"):
        wm_mod.WindowManager.reset()
    opt_mod = sys.modules.get("pyfiji.ij1.options")
    if opt_mod is not None and hasattr(opt_mod, "debug_mode"):
        opt_mod.debug_mode = False
    scripting_mod = sys.modules.get("pyfiji.ext.scripting")
    if scripting_mod is not None and hasattr(scripting_mod, "unregister_python_extensions"):
        scripting_mod.unregister_python_extensions()
    pipeline_mod = sys.modules.get("pyfiji.ext.pipeline")
    if pipeline_mod is not None and hasattr(pipeline_mod, "clear_custom_steps"):
        pipeline_mod.clear_custom_steps()


def _undo_application(m, saved):
    """Shut `ij.ImageJ`'s two process-wide doors after every test, and put its three flags
    back ([#630](https://github.com/aseeber/PyFiji/issues/630)).

    `_no_leaked_dialog_door`'s caution applied to the seams `File ▸ Quit` runs on, and this
    is the one where what leaks would **end the pytest process**. Any module that builds a
    `MainWindow` leaves `imagej.dispose_listener` pointing at the widget's `close` and
    `imagej.exit_listener` at `QApplication.quit`; the next test to drive `Quit` — and
    `tests/test_menus.py` walks the menu, so any later sweep over `BUILT_LABELS` reaches it
    — would then hide somebody else's fixture window and ask Qt to leave its event loop.

    `imagej.exit_when_quitting` is what stops that being fatal today: `ImageJ.java:764` sets
    it in `main` and `pyfiji.__main__` is the only place in the tree that does, so the second
    listener is unreachable in a test however the row is driven. **That is a reason to have
    this fixture and not a reason to skip it** — it is one `exit_when_quitting = True` in a
    future test away from being the failure mode `_no_leaked_file_chooser_door` records, and
    the first listener leaks without any flag at all.

    `imagej.reset` is the flags and not the doors, for the rule those fixtures state from
    the other side: a door is `ui/`'s to open, so it is this file's to shut. After rather
    than before, like the fixtures around it, so a test that installed a recorder can still
    inspect what it captured.
    """

    m.imagej.dispose_listener = None
    m.imagej.exit_listener = None
    m.imagej.exit_when_quitting = False
    m.imagej.reset()


_UNDO_STEPS = (
    _undo_toolbar,
    _undo_text_window,
    _undo_sync_windows,
    _undo_screen,
    _undo_roi_manager,
    _undo_printer,
    _undo_interpreter_statics,
    _undo_fitter,
    _undo_finder,
    _undo_file_chooser,
    _undo_event_listeners,
    _undo_editor,
    _undo_drawing_colours,
    _undo_dialog,
    _undo_control_panel,
    _undo_color_picker,
    _undo_clipboard,
    _undo_b35_state,
    _undo_application,
)


@pytest.fixture(autouse=True)
def _no_leaked_ij1_state():
    """Shut every door the `_undo_*` steps above close, after each test; nineteen fixtures as one.

    What each step resets, and why, is on its own docstring. This function owns only what
    must be read *before* the test (the Roi colour, the toolbar's colours and values, and
    the open dialog's default directory) and the ordering:

    * setup, in the old alphabetical order: the b35 slots, then the drawing colours, then the
      file chooser's default directory;
    * teardown, every step in the reverse order, **each one isolated**: pytest ran the
      separate fixtures' teardowns independently, so one raising did not stop the rest. The
      first error is re-raised once every step has run. The old `_no_leaked_b35_state` ran in
      a `try/finally`, and so does this, so a failing test still reaches every reset.

    After rather than before, like the family: a test that installed a recorder can still
    inspect what it captured.
    """
    m = _ij1_state_modules()
    saved = {
        "roi_color": m.roi.ROI_COLOR,
        "show_listener": m.image_plus.show_listener,
    }
    # `_no_leaked_b35_state`'s setup.
    m.color_thresholder.instance = None
    m.IJ.protect_status_bar(False)
    # `_no_leaked_drawing_colours`' setup: saved on the way in, not reset to a literal.
    saved["colours"] = (m.toolbar.FOREGROUND_COLOR, m.toolbar.BACKGROUND_COLOR,
                        m.toolbar.FOREGROUND_VALUE, m.toolbar.BACKGROUND_VALUE)
    # `_no_leaked_file_chooser_door`'s setup.
    saved["default_dir"] = m.open_dialog.get_default_directory()
    try:
        yield
    finally:
        first_error = None
        for step in _UNDO_STEPS:
            try:
                step(m, saved)
            except BaseException as exc:  # run every step; the first error is re-raised below
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise first_error


@pytest.fixture(autouse=True)
def _no_launch_off_this_suite():
    """Nothing in this suite opens an Explorer window or a browser tab.

    The module docstring's rule is that nothing here takes a mouse grab or paints on anybody's
    desktop, and `ij1/outside.py` is the one module whose whole job is to paint on it — the seven
    `File ▸ Show Folder` rows hand a folder to the shell and the four `Help` rows hand it a URL
    ([#158](https://github.com/aseeber/PyFiji/issues/158)). So `PERFORM` is replaced for every
    test, and the *record* is what a test reads: `outside.HANDOFFS` holds the door, the resolved
    argument vector, ij1's wait discipline and the line that asked.

    **Autouse and unconditional, because the failure mode is not a red test.** A file that forgot
    to swap it would pass while opening 33 windows on whoever ran it, and by the time anybody
    noticed, the suite would be the thing that did it. The same argument as
    `_no_leaked_dialog_door` above, one door further out.

    The status is `0` because that is what the one caller reading a status expects: `openURL`'s
    Linux arm keeps the first browser whose `which` answers `0` (`BrowserLauncher.java:114`).
    A stand-in returning `None` would make that loop find no browser on a platform PyFiji does
    not run on anyway, which is a silently different transcription rather than a test failure.

    `HANDOFFS` is cleared **before** as well as after: a test asserting *the* handoff a row made
    should not have to know what the file before it did.
    """
    from pyfiji.ij1 import outside

    real = outside.PERFORM
    outside.PERFORM = lambda handoff: 0
    outside.HANDOFFS.clear()
    yield
    outside.PERFORM = real
    outside.HANDOFFS.clear()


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
        except Exception as e:
            pytest.fail(f"[{label}] {row['file']} is {why} and re-fetching "
                        f"{row['url']} failed: {type(e).__name__}: {e}. Run "
                        f"`python tools/samples_survey.py --fetch`")
        assert ss.matches(path, row) is None, f"{row['file']} is not the table's bytes"
        return path

    return ensure


@pytest.fixture(scope="session")
def fetched_url():
    """`url -> bytes`: what the network serves, out of the build tree.

    Only `URLOpener`'s static default is in the table, and any other URL a test wants is
    served from bytes the test itself supplies — see `served_urls` below, which is the
    fixture tests actually install.

    **Fails by name, never skips**, `cached_sample`'s rule: the digest table is committed,
    so a mismatch is either a cold build tree (repaired here) or bytes that moved upstream
    (a finding, not a skip).
    """
    import pathlib
    import sys

    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import url_open_survey as us

    def ensure(url):
        row = us.row()
        assert url == row["url"], f"{url} is not the table's URL, {row['url']}"
        us.URLS.mkdir(parents=True, exist_ok=True)
        path = us.URLS / row["file"]
        why = us.matches(path, row)
        if why is not None:
            try:
                path.write_bytes(us.fetch(url))
            except Exception as e:
                pytest.fail(f"{row['file']} is {why} and re-fetching {url} failed: "
                            f"{type(e).__name__}: {e}. Run "
                            "`python tools/url_open_survey.py --fetch`")
            assert us.matches(path, row) is None, "not the table's bytes"
        return path.read_bytes()

    return ensure


@pytest.fixture
def served_urls():
    """`{url: bytes}` behind `opener.url_bytes`, for the length of one test.

    **WHAT THIS SUBSTITUTION CANNOT WITNESS: the transfer.** `opener.url_bytes` is the one
    socket in `ij1/`, and replacing it means no assertion reached through this fixture says
    anything about the request — not the `%20` escaping `openURL` applies at
    `Opener.java:450-451` and then hands to `urlopen`, not a redirect, not a content
    encoding, not the `IJ.error("Open URL", …)` a failed fetch produces (`:479-485`).
    CONTEXT.md's **thirty-fifth** caution is that a substituted layer is invisible to
    everything through it, and its rule is that the naming belongs here, at the
    installation. So: **every cell asserted through this fixture is silent about the
    network.**

    What covers the fetch instead is `fetched_url` above, which performs the **real**
    request through `url_open_survey.fetch` whenever `build/urls` is cold or stale, and
    certifies the result against the committed digest — so the bytes these tests are
    handed are bytes the network actually served, even though the moment of serving them
    is not inside the test.

    Why substitute at all rather than let the tests fetch: the URL string is part of what
    is being asserted. `img.fi` records it, so a test cannot point the row at
    `http://localhost:…` and still compare against Fiji's cell.

    Requests are recorded on `.requested`, because for two of the rules under test the
    *request* is the observable: `openURL` escapes spaces (`:450-451`) and `URLOpener`
    prefixes a missing scheme (`:73-74`), and both are only visible in what the arm asked
    for. A test that inspected the returned image could not tell them from a no-op.
    """
    from pyfiji.ij1 import opener

    class Served(dict):
        """`{url: bytes}`, plus every URL actually asked for, in order."""

        requested: list

    served = Served()
    served.requested = []
    real = opener.url_bytes

    def stub(url):
        served.requested.append(url)
        if url not in served:
            raise OSError(f"nothing served for {url}; served: {sorted(served)}")
        return served[url]

    opener.url_bytes = stub
    yield served
    opener.url_bytes = real


@pytest.fixture
def sample_row_state():
    """The globals `command_survey.precondition` installs, put back afterwards.

    `image_plus.show_listener` is **process-wide** and `precondition` sets it to a
    frame-arithmetic stand-in, so leaving it behind would give any later test that shows
    an image a window with no widget. `prefs.reset()` after, because `precondition` calls
    `load()` and a loaded table is not the state other files expect.

    **`image_plus.clipboard` joined the list with
    [#304](https://github.com/aseeber/PyFiji/issues/304)**, which built it and made
    `precondition` fill it (`imp.copy(False)`, the line of the reference's `reset()` this
    had been missing). It is ij1's `static` and so process-wide too, and a leaked one holds
    a whole `ImagePlus` alive *and* moves the `clip` observable for any later test that
    reads a snapshot without staging a precondition first. `reset_clipboard()` is
    `ImagePlus.resetClipboard`, which is what the reference calls between rows.

    **Not autouse here**, which is the whole reason it is a separate fixture: an autouse
    fixture in `conftest.py` runs for every test in the suite, and `prefs.reset()` after
    each of 1400 tests is a different suite. The two files that want it declare a
    one-line autouse fixture that requests this one.

    **`IJ.error`'s other two observables joined the list with
    [#509](https://github.com/aseeber/PyFiji/issues/509)**, and the shape of the gap is the
    finding rather than the fix. `IJ.error` writes *four* process-wide things —
    `logs.append` (`ij.py:1450`), `last_error_message` (`:1449`), `macro.abort()` (`:1454`)
    and, on the arms that beep, `beeps` — and this fixture put back exactly the two that
    accumulate. The two it missed are the two a *notice* is graded against: #509 built
    `IJ.show_message` as the channel that writes **none** of the four, so every assertion
    distinguishing the notice from the error reads `macro.aborted()` and
    `get_error_message()`, and both had been inherited rather than established. Seven tests
    across three files passed alone and failed in the suite for it.

    **Both ends, not just teardown**, which is the half that actually closes it: a
    teardown-only reset protects the file *after* a requesting file and cannot protect a
    requesting file's own first test from the ~hundreds of files that never request this
    one. `macro.reset_abort` exists for this (`macro.py:111-115`, *"so a test cannot leave
    it set for the next one"*) and `get_error_message` drains as it reads (`:1468-1470`),
    which is why the mailbox is emptied by reading it rather than by assignment.
    """
    from pyfiji.ij1 import image_plus, macro, prefs
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.undo import NOTHING, Undo
    from pyfiji.ij1.window_manager import WindowManager

    saved_listener = image_plus.show_listener
    macro.reset_abort()
    IJ.get_error_message()
    yield
    image_plus.show_listener = saved_listener
    image_plus.reset_clipboard()
    WindowManager.reset()
    Undo.setup(NOTHING, None)
    IJ.logs.clear()
    IJ.beeps = 0
    macro.reset_abort()
    IJ.get_error_message()
    prefs.reset()


@pytest.fixture(scope="session")
def real_fonts(app):
    """Skip, loudly, when the platform cannot supply ij1's menu font.

    Without this the suite would quietly assert a fallback font's metrics and
    report a passing test that measured nothing.
    """
    from PySide6.QtGui import QFontInfo

    from pyfiji.ui.fonts import ij_font

    f = ij_font(menus.menu_font_size())
    info = QFontInfo(f)
    if info.pixelSize() != menus.menu_font_size() or not info.family():
        pytest.skip(f"no font database: {fonts.UI_FONT_FAMILIES[0]} "
                    f"{menus.menu_font_size()}px resolved to "
                    f"{info.family()!r} at {info.pixelSize()}px")
    if info.family() not in fonts.UI_FONT_FAMILIES:
        pytest.skip(f"no metric-compatible face: resolved to {info.family()!r}")
    return f
