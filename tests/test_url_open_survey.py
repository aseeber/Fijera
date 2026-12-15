"""`url_open_survey.findings`: one planted fault per clause tag, synthetic bytes only."""
from __future__ import annotations

import hashlib
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import url_open_survey

URL = "http://example.invalid/ij/images/x.gif"


def _row(tmp_path):
    data = b"specimen"
    (tmp_path / "x.gif").write_bytes(data)
    return {"what": "URLOpener.url", "url": URL, "file": "x.gif",
            "bytes": str(len(data)), "sha256": hashlib.sha256(data).hexdigest()}


def test_clean(tmp_path):
    assert url_open_survey.findings([_row(tmp_path)], tmp_path, URL) == []


def test_digest_tag_differs(tmp_path):
    r = _row(tmp_path)
    (tmp_path / "x.gif").write_bytes(b"specimeX")
    got = url_open_survey.findings([r], tmp_path, URL)
    assert len(got) == 1 and got[0].startswith("digest: x.gif: digest differs")


def test_digest_tag_absent(tmp_path):
    r = _row(tmp_path)
    (tmp_path / "x.gif").unlink()
    got = url_open_survey.findings([r], tmp_path, URL)
    assert len(got) == 1 and got[0].startswith("digest: x.gif: absent")


def test_url_tag(tmp_path):
    got = url_open_survey.findings([_row(tmp_path)], tmp_path, URL + "2")
    assert got == [f"url: URLOpener.url is {URL}2, table says {URL}"]
