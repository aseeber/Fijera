"""Cross-platform core runtime tests for Linux, macOS, and Windows (Brief B15-1).

Simulates `sys.platform = "linux"` and `sys.platform = "darwin"` via `monkeypatch` so
every POSIX branch in `ij`, `outside`, `browser_launcher`, `system_properties`, and
`prefs` is exercised cleanly without spawning any external process, opening any window,
or touching the host's real home directory.
"""
from __future__ import annotations

import ctypes
import os
import sys
import types
from pathlib import Path

import pytest

from pyfiji.ij1 import browser_launcher, ij, outside, prefs, system_properties
from pyfiji.ij1.ij import IJ

# ---------------------------------------------------------------------------
# 1. Platform predicates on IJ
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("plat,win,mac,linux", [
    ("win32", True, False, False),
    ("linux", False, False, True),
    ("linux2", False, False, True),
    ("darwin", False, True, False),
])
def test_platform_predicates(monkeypatch, plat, win, mac, linux):
    monkeypatch.setattr(sys, "platform", plat)
    assert IJ.is_windows() is win
    assert IJ.is_macintosh() is mac
    assert IJ.is_mac_osx() is mac
    assert IJ.is_linux() is linux


# ---------------------------------------------------------------------------
# 2. Memory queries without ctypes.windll on Linux & macOS
# ---------------------------------------------------------------------------

def _hide_windll(monkeypatch):
    """Ensure POSIX memory paths never touch `ctypes.windll`."""
    if hasattr(ctypes, "windll"):
        monkeypatch.delattr(ctypes, "windll")


def test_linux_memory_reads_proc_files_without_windll(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    _hide_windll(monkeypatch)

    proc_status = tmp_path / "status"
    proc_status.write_text(
        "Name:\tpython3\n"
        "VmPeak:\t  200000 kB\n"
        "VmRSS:\t   65536 kB\n",
        encoding="utf-8",
    )
    proc_meminfo = tmp_path / "meminfo"
    proc_meminfo.write_text(
        "MemTotal:       16777216 kB\n"
        "MemFree:         8000000 kB\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(ij, "_PROC_SELF_STATUS", str(proc_status))
    monkeypatch.setattr(ij, "_PROC_MEMINFO", str(proc_meminfo))

    assert ij.current_memory() == 65536 * 1024
    assert ij.max_memory() == 16777216 * 1024
    # 64 MB of 16384 MB -> 0% -> <1%
    assert ij.free_memory() == "64MB of 16384MB (<1%)"


def test_linux_memory_falls_back_to_resource_and_sysconf(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    _hide_windll(monkeypatch)

    monkeypatch.setattr(ij, "_PROC_SELF_STATUS", str(tmp_path / "missing_status"))
    monkeypatch.setattr(ij, "_PROC_MEMINFO", str(tmp_path / "missing_meminfo"))

    fake_resource = types.SimpleNamespace(
        RUSAGE_SELF=0,
        getrusage=lambda who: types.SimpleNamespace(ru_maxrss=51200),  # 50 MiB in KiB
    )
    monkeypatch.setitem(sys.modules, "resource", fake_resource)

    sysconf_table = {"SC_PHYS_PAGES": 262144, "SC_PAGE_SIZE": 4096}  # 1024 MiB
    monkeypatch.setattr(os, "sysconf", sysconf_table.__getitem__, raising=False)

    assert ij.current_memory() == 51200 * 1024
    assert ij.max_memory() == 262144 * 4096
    assert ij.free_memory() == "50MB of 1024MB (4%)"


def test_darwin_memory_uses_resource_bytes_and_sysctl(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    _hide_windll(monkeypatch)

    # On macOS, ru_maxrss is already in bytes (NOT KiB).
    used_bytes = 128 * 1024 * 1024
    total_bytes = 8 * 1024 * 1024 * 1024

    fake_resource = types.SimpleNamespace(
        RUSAGE_SELF=0,
        getrusage=lambda who: types.SimpleNamespace(ru_maxrss=used_bytes),
    )
    monkeypatch.setitem(sys.modules, "resource", fake_resource)

    # Simulate macOS where os.sysconf("SC_PHYS_PAGES") raises ValueError.
    def fail_sysconf(name):
        raise ValueError(f"unrecognized configuration name: {name}")

    monkeypatch.setattr(os, "sysconf", fail_sysconf, raising=False)

    calls = []

    def fake_check_output(cmd, **kwargs):
        calls.append(cmd)
        assert cmd == ["sysctl", "-n", "hw.memsize"]
        return f"{total_bytes}\n"

    monkeypatch.setattr(ij.subprocess, "check_output", fake_check_output)

    assert ij.current_memory() == used_bytes
    assert ij.max_memory() == total_bytes
    assert calls == [["sysctl", "-n", "hw.memsize"]]
    assert ij.free_memory() == "128MB of 8192MB (1%)"


def test_darwin_memory_uses_sysconf_when_available(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    _hide_windll(monkeypatch)

    sysconf_table = {"SC_PHYS_PAGES": 524288, "SC_PAGE_SIZE": 4096}
    monkeypatch.setattr(os, "sysconf", sysconf_table.__getitem__, raising=False)
    monkeypatch.setattr(
        ij.subprocess,
        "check_output",
        lambda *a, **kw: pytest.fail("sysctl should not run when sysconf succeeds"),
    )

    assert ij.max_memory() == 524288 * 4096


@pytest.mark.parametrize("plat", ["linux", "darwin"])
def test_posix_memory_degrades_cleanly_to_zero_when_unavailable(monkeypatch, tmp_path, plat):
    monkeypatch.setattr(sys, "platform", plat)
    _hide_windll(monkeypatch)

    monkeypatch.setattr(ij, "_PROC_SELF_STATUS", str(tmp_path / "nope"))
    monkeypatch.setattr(ij, "_PROC_MEMINFO", str(tmp_path / "nope"))
    monkeypatch.setitem(sys.modules, "resource", None)  # causes ImportError
    monkeypatch.setattr(
        os,
        "sysconf",
        lambda name: (_ for _ in ()).throw(OSError("unavailable")),
        raising=False,
    )
    monkeypatch.setattr(
        ij.subprocess,
        "check_output",
        lambda *a, **kw: (_ for _ in ()).throw(FileNotFoundError("no sysctl")),
    )

    assert ij.current_memory() == 0
    assert ij.max_memory() == 0
    assert ij.free_memory() == "0K"


# ---------------------------------------------------------------------------
# 3. outside._perform & browser_launcher dispatch on mocked Linux & macOS
# ---------------------------------------------------------------------------

def test_outside_desktop_open_on_darwin_invokes_open(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    spawned = []
    monkeypatch.setattr(outside.subprocess, "Popen", lambda argv: spawned.append(argv))
    if hasattr(outside.os, "startfile"):
        monkeypatch.delattr(outside.os, "startfile")

    assert outside.desktop_open("/Users/alice/Pictures", "SimpleCommands.java:256-257") is None
    assert spawned == [["open", "/Users/alice/Pictures"]]


def test_outside_desktop_open_on_linux_invokes_xdg_open(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    spawned = []
    monkeypatch.setattr(outside.shutil, "which", lambda cmd: "/usr/bin/xdg-open" if cmd == "xdg-open" else None)
    monkeypatch.setattr(outside.subprocess, "Popen", lambda argv: spawned.append(argv))
    if hasattr(outside.os, "startfile"):
        monkeypatch.delattr(outside.os, "startfile")

    assert outside.desktop_open("/home/alice/images", "SimpleCommands.java:256-257") is None
    assert spawned == [["xdg-open", "/home/alice/images"]]


def test_outside_desktop_open_on_linux_falls_back_to_webbrowser_for_urls(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    opened_urls = []
    monkeypatch.setattr(outside.shutil, "which", lambda cmd: None)
    monkeypatch.setattr(outside.webbrowser, "open", opened_urls.append)
    monkeypatch.setattr(
        outside.subprocess,
        "Popen",
        lambda argv: pytest.fail("Popen must not run when xdg-open is absent"),
    )

    assert outside.desktop_open("https://imagej.net/ij", "SimpleCommands.java:256-257") is None
    assert opened_urls == ["https://imagej.net/ij"]


def test_outside_desktop_open_on_linux_raises_when_xdg_open_missing_for_path(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    monkeypatch.setattr(outside.shutil, "which", lambda cmd: None)
    monkeypatch.setattr(
        outside.webbrowser,
        "open",
        lambda url: pytest.fail("webbrowser must not be called for local paths"),
    )

    with pytest.raises(FileNotFoundError, match="xdg-open"):
        outside.desktop_open("/home/alice/images", "SimpleCommands.java:256-257")


def test_outside_process_xdg_open_url_falls_back_to_webbrowser_on_linux(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(outside, "PERFORM", outside._perform)

    opened_urls = []

    def missing_popen(argv):
        raise FileNotFoundError("xdg-open not found")

    monkeypatch.setattr(outside.subprocess, "Popen", missing_popen)
    monkeypatch.setattr(outside.webbrowser, "open", opened_urls.append)

    assert outside.runtime_exec(("xdg-open", "https://imagej.net/ij"), "BrowserLauncher.java:120") is None
    assert opened_urls == ["https://imagej.net/ij"]


def test_browser_launcher_on_mocked_linux_dispatches_xdg_open(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(
        outside,
        "PERFORM",
        lambda handoff: 0 if handoff.argv == ("which", "xdg-open") else 1,
    )

    browser_launcher.open_url("https://imagej.net/ij")

    assert [h.argv for h in outside.HANDOFFS] == [
        ("which", "xdg-open"),
        ("xdg-open", "https://imagej.net/ij"),
    ]
    assert outside.HANDOFFS[0].waits is True
    assert outside.HANDOFFS[1].waits is False


def test_browser_launcher_on_mocked_linux_survives_missing_which_binary(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")

    def perform(handoff):
        if handoff.argv[0] == "which":
            raise FileNotFoundError("which not installed")
        return 0

    monkeypatch.setattr(outside, "PERFORM", perform)
    monkeypatch.setattr(
        browser_launcher.shutil,
        "which",
        lambda name: "/usr/bin/xdg-open" if name == "xdg-open" else None,
    )

    browser_launcher.open_url("https://imagej.net/ij")

    assert outside.HANDOFFS[-1].argv == ("xdg-open", "https://imagej.net/ij")
    assert outside.HANDOFFS[-1].waits is False


def test_browser_launcher_on_mocked_darwin_takes_mac_arm(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")

    browser_launcher.open_url("https://imagej.net/ij")
    assert outside.HANDOFFS == [
        outside.Handoff(
            "process",
            ("open", "https://imagej.net/ij"),
            False,
            "Functions.java:5210",
        ),
    ]


# ---------------------------------------------------------------------------
# 4. system_properties on mocked Linux & macOS
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("plat,expected_os", [
    ("linux", "Linux"),
    ("darwin", "Darwin"),
])
def test_system_properties_on_mocked_posix(monkeypatch, tmp_path, plat, expected_os):
    monkeypatch.setattr(sys, "platform", plat)
    fake_home = "/home/alice" if plat == "linux" else "/Users/alice"
    monkeypatch.setattr(os.path, "expanduser", lambda p: fake_home if p == "~" else p)
    monkeypatch.setattr(system_properties.tempfile, "gettempdir", lambda: "/tmp")

    assert system_properties.get_property("os.name") == expected_os
    assert system_properties.get_property("file.separator") == "/"
    assert system_properties.get_property("path.separator") == ":"
    assert system_properties.get_property("line.separator") == "\n"
    assert system_properties.answers("line.separator") is True
    assert system_properties.get_property("user.home") == fake_home
    assert system_properties.get_property("java.io.tmpdir") == "/tmp"
    assert ":" in system_properties.get_property("python.path") or len(sys.path) <= 1


def test_system_properties_line_separator_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert system_properties.get_property("line.separator") == os.linesep
    assert system_properties.get_property("file.separator") == os.sep
    assert system_properties.get_property("path.separator") == os.pathsep


# ---------------------------------------------------------------------------
# 5. prefs & ij.get_directory path resolution on mocked POSIX + PermissionError
# ---------------------------------------------------------------------------

def test_prefs_paths_on_mocked_linux(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.chdir(tmp_path)
    prefs.reset()

    fake_home = "/home/alice"
    monkeypatch.setattr(os.path, "expanduser", lambda p: fake_home if p == "~" else p)

    assert prefs.prefs_dir() == "/home/alice/.imagej"
    assert prefs.imagej_dir().endswith("/")
    assert not prefs.imagej_dir().endswith("\\")

    # Temporarily clear the test session's pyfiji_prefs_dir override to inspect default POSIX path
    saved_override = prefs.pyfiji_prefs_dir()
    prefs.set_pyfiji_prefs_dir(None)
    try:
        assert prefs.pyfiji_prefs_dir() == "/home/alice/Fijera"
        assert prefs.pyfiji_prefs_path().as_posix().endswith("/home/alice/Fijera/Fijera_Prefs.txt")
    finally:
        prefs.set_pyfiji_prefs_dir(saved_override)

    # Home rung resolves ~/.imagej/IJ_Prefs.txt
    home_dir = tmp_path / "linux_home"
    (home_dir / ".imagej").mkdir(parents=True)
    expected = home_dir / ".imagej" / prefs.PREFS_NAME
    expected.write_text("menu.size=14\n", encoding="latin-1")
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home_dir))
    assert prefs.prefs_path() == expected

    # ij.get_directory uses '/' on Linux
    dl = ij.get_directory("downloads")
    assert dl == f"/home/alice/{ij.DOWNLOADS_FOLDER_NAME}/"
    luts = ij.get_directory("luts")
    assert luts.endswith("/luts/")


def test_prefs_paths_on_mocked_darwin(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.chdir(tmp_path)
    prefs.reset()

    fake_home = "/Users/alice"
    monkeypatch.setattr(os.path, "expanduser", lambda p: fake_home if p == "~" else p)

    assert prefs.prefs_dir() == "/Users/alice/Library/Preferences"
    assert ij.get_directory("temp") == "/tmp/"

    saved_override = prefs.pyfiji_prefs_dir()
    prefs.set_pyfiji_prefs_dir(None)
    try:
        assert prefs.pyfiji_prefs_dir() == "/Users/alice/Fijera"
    finally:
        prefs.set_pyfiji_prefs_dir(saved_override)

    # Home rung prefers ~/Library/Preferences/IJ_Prefs.txt on macOS
    home_dir = tmp_path / "mac_home"
    mac_prefs = home_dir / "Library" / "Preferences" / prefs.PREFS_NAME
    mac_prefs.parent.mkdir(parents=True)
    mac_prefs.write_text("menu.size=14\n", encoding="latin-1")
    monkeypatch.setattr(Path, "home", staticmethod(lambda: home_dir))
    assert prefs.prefs_path() == mac_prefs


def test_prefs_handles_permission_error_gracefully(monkeypatch, tmp_path):
    """Sandboxed environments can raise PermissionError on Path.exists() for home paths."""
    monkeypatch.chdir(tmp_path)
    prefs.reset()

    def deny_exists(self):
        raise PermissionError(13, "Access is denied", str(self))

    monkeypatch.setattr(Path, "exists", deny_exists)

    assert prefs.prefs_path() is None
    assert prefs.custom_prefs_path() is None
    assert prefs.prefs_dir()  # still resolves home rung unconditionally
    assert prefs.load() is None
    assert prefs.loaded_path() is None


def test_prefs_path_handles_missing_home_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    prefs.reset()

    def no_home():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(Path, "home", staticmethod(no_home))
    assert prefs.prefs_path() is None
