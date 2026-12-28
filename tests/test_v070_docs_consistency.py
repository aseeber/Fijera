"""NOT A TRANSCRIPTION — v0.7.0 documentation consistency regression checks."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

_UPDATED_DOCS = (
    "docs/migrating-from-fiji.md",
    "docs/scripting.md",
    "docs/getting-started.md",
    "docs/validation.md",
    "docs/releases/v0.7.0.md",
    "docs/agents/handover.md",
)


def _read_lf(rel: str) -> str:
    path = ROOT / rel
    assert path.is_file(), f"missing {rel}"
    raw = path.read_bytes()
    assert b"\r\n" not in raw, f"{rel} must use LF line endings"
    return raw.decode("utf-8")


def test_v070_updated_docs_use_lf_line_endings() -> None:
    for rel in _UPDATED_DOCS:
        _read_lf(rel)


def test_scripting_doc_matches_live_api_count_and_ij_text() -> None:
    from fijera import api

    text = _read_lf("docs/scripting.md")
    live_count = len(api.__all__)
    assert live_count == 241
    assert f"all {live_count} `fijera.api` exports" in text
    assert "all 169 `fijera.api` exports" not in text
    assert "| `ij.text` |" in text
    assert "`TextPanel`" in text and "`TextWindow`" in text
    assert "ij.text" in text
    assert "java.awt.Color" in text and "java.io.File" in text


def test_getting_started_and_v070_release_notes_list_fast_and_science_extras() -> None:
    gs = _read_lf("docs/getting-started.md")
    for extra in ('"fijera[fast]"', '"fijera[science]"'):
        assert extra in gs, f"docs/getting-started.md missing {extra}"

    v070 = _read_lf("docs/releases/v0.7.0.md")
    for extra in ('"fijera[fast]"', '"fijera[science]"'):
        assert extra in v070, f"docs/releases/v0.7.0.md missing {extra}"
    assert "builds on `v0.6.0`" not in v070
    assert "v0.5.0" in v070
    assert "157 -> 169" not in v070
    assert "157 -> 241" in v070
    assert "Post-`v0.7.0`" not in v070


def test_handover_does_not_claim_v060_is_tagged() -> None:
    handover = _read_lf("docs/agents/handover.md")
    assert "`v0.6.0` is tagged" not in handover
    assert "tags stop at `v0.5.0`" in handover


def test_migrating_from_fiji_fixes_stale_multiscene_java_and_ims_claims() -> None:
    text = _read_lf("docs/migrating-from-fiji.md")

    # Multi-scene ND2/CZI/LIF are selectable via list_scenes() and scene=/position=.
    assert "Export a single position, scene, or tile before opening" not in text
    assert "list_scenes(" in text
    assert "scene=" in text and "position=" in text

    # run_fiji_python() supports scoped java.awt.Color and java.io.File shims.
    assert "java.awt.Color" in text and "java.io.File" in text
    assert "run_fiji_python()" in text

    # .ims / .h5 are supported via optional h5py in fijera[science], not unsupported.
    assert "`.vsi`, `.oir`, and `.ims` have no Fijera reader" not in text
    assert "h5py" in text and "fijera[science]" in text
    assert "`.ims`" in text and "`.h5`" in text


def test_validation_doc_reflects_v070_metrics_and_preserves_history() -> None:
    text = _read_lf("docs/validation.md")
    assert "## Results at v0.7.0" in text
    assert "## Results at v0.6.0" not in text
    for expected in (
        "42/42",
        "241",
        "440",
        "61",
        "154/161",
        "148/148",
        "all 148 portable specs",
        "ce9bf067",
        "153/240",
    ):
        assert expected in text, f"docs/validation.md missing {expected!r}"
