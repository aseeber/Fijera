"""`.gitattributes` pins the byte-compared reference files to LF, and they are LF."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WAYFINDER = ROOT / "docs" / "wayfinder"

PIN_LINES = (
    "docs/wayfinder/smfret-reference/hel1_spotf_finding.canonical.json -text",
    "docs/wayfinder/command-effects*.tsv -text",
)

CRLF_PIN_LINES = (
    "docs/wayfinder/slice-showinfo.txt text eol=crlf",
    "docs/wayfinder/smfret-reference/hel1_spotf_spots.csv text eol=crlf",
    "docs/wayfinder/smfret-reference/output-manifest.tsv text eol=crlf",
)

CRLF_PIN_PATHS = (
    "slice-showinfo.txt",
    "smfret-reference/hel1_spotf_spots.csv",
    "smfret-reference/output-manifest.tsv",
)

TSV_NAMES = (
    "command-effects.tsv",
    "command-effects.a.tsv",
    "command-effects.b.tsv",
    "command-effects-env.tsv",
    "command-effects-env.a.tsv",
    "command-effects-env.b.tsv",
)


def test_gitattributes_is_lf_and_carries_the_pins():
    raw = (ROOT / ".gitattributes").read_bytes()
    assert b"\r" not in raw
    lines = raw.decode("utf-8").splitlines()
    for pin in PIN_LINES:
        assert pin in lines, pin


def test_pinned_files_exist_and_hold_no_cr_bytes():
    paths = [WAYFINDER / "smfret-reference" / "hel1_spotf_finding.canonical.json"]
    paths += [WAYFINDER / n for n in TSV_NAMES]
    assert sorted(p.name for p in WAYFINDER.glob("command-effects*.tsv")) == sorted(TSV_NAMES)
    for path in paths:
        assert path.is_file(), path
        assert b"\r" not in path.read_bytes(), path


def test_crlf_hashed_wayfinder_files_are_pinned_and_hold_crlf():
    lines = (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    for pin in CRLF_PIN_LINES:
        assert pin in lines, pin
    for rel in CRLF_PIN_PATHS:
        path = WAYFINDER / rel
        assert path.is_file(), path
        assert b"\r\n" in path.read_bytes(), path
