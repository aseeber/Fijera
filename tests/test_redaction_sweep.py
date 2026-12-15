"""`tools/redaction_sweep.findings` over small planted files, never the whole tree."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import redaction_sweep

# Spelled in halves so this file is itself clean under the sweep.
_NAME = "And" + "rew"
_HOME = "C:" + "\\Us" + "ers\\x"


def test_clean_file_has_no_findings(tmp_path):
    f = tmp_path / "ok.txt"
    f.write_text("nothing to see\n", encoding="utf-8")
    assert redaction_sweep.findings(paths=[f]) == []


def test_forbidden_hit_is_tagged(tmp_path):
    f = tmp_path / "bad.txt"
    f.write_text(f"fine\nowner {_NAME} here\nat {_HOME}\n", encoding="utf-8")
    got = redaction_sweep.findings(paths=[f])
    assert len(got) == 2
    assert all(g.startswith("forbidden:") for g in got)
    assert any("account name" in g and ":2 " in g for g in got)
    assert any("home directory" in g and ":3 " in g for g in got)


def test_unread_file_is_tagged(tmp_path):
    f = tmp_path / "blob.txt"
    f.write_bytes(b"\xff\xfe\x00\x80 not utf8")
    got = redaction_sweep.findings(paths=[f])
    assert len(got) == 1
    assert got[0].startswith("unread:")


def test_non_text_suffix_is_skipped(tmp_path):
    f = tmp_path / "pic.png"
    f.write_text(_NAME, encoding="utf-8")
    assert redaction_sweep.findings(paths=[f]) == []
