"""`menutree.findings` -- the offline `--check` gates, from injected verdicts.

No Qt, no install, no desktop: the verdicts are handed in rather than measured.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import menutree


def _tags(bad):
    return [line.split(":", 1)[0] for line in bad]


def test_nothing_injected_is_clean():
    assert menutree.findings() == []


def test_all_passing_is_clean_and_declined_is_not_a_finding():
    bad = menutree.findings({"a.tsv": True, "b.tsv": True}, True,
                            {"menu-geometry.tsv": None, "b.tsv": True})
    assert bad == []


def test_origins_failure():
    bad = menutree.findings({"a.tsv": False, "b.tsv": True}, True, {})
    assert _tags(bad) == ["origins-failed"]
    assert "a.tsv" in bad[0]


def test_parks_failure():
    assert _tags(menutree.findings({"a.tsv": True}, False, {})) == ["parks-failed"]


def test_check_failure():
    bad = menutree.findings({}, None, {"a.tsv": False, "b.tsv": None})
    assert _tags(bad) == ["check-failed"]
    assert "a.tsv" in bad[0]


def test_each_gate_reports_apart():
    bad = menutree.findings({"a.tsv": False}, False, {"a.tsv": False})
    assert _tags(bad) == ["origins-failed", "parks-failed", "check-failed"]


def test_imports_on_an_interpreter_without_windows_ctypes():
    """`menupopup` and `menutree` import where `ctypes` has no Windows half."""
    import subprocess

    root = Path(__file__).resolve().parent.parent
    code = (
        "import ctypes, sys\n"
        "for n in ('WinDLL', 'WINFUNCTYPE'):\n"
        "    if hasattr(ctypes, n):\n"
        "        delattr(ctypes, n)\n"
        "sys.modules.pop('ctypes.wintypes', None)\n"
        "sys.modules['ctypes.wintypes'] = None\n"
        f"sys.path[:0] = [{str(root / 'tools')!r}, {str(root / 'src')!r}]\n"
        "import menupopup, menutree\n"
        "assert menutree.findings() == []\n"
        "assert len(menutree.findings({'a.tsv': False}, True, {})) == 1\n"
        "try:\n"
        "    menupopup.u32.GetDC(0)\n"
        "except OSError:\n"
        "    pass\n"
        "else:\n"
        "    raise SystemExit('GetDC did not raise OSError')\n"
    )
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
