"""The committed smFRET reference's own shape is part of its evidence.

[#79](https://github.com/aseeber/PyFiji/issues/79) is the reference run; this asserts what
the committed files say **about each other**, which is the only thing assertable before the
port exists. `measuring.md`: *"the reference's own shape is part of its evidence — assert the
counts in the suite, because a reference that has quietly lost a column still reports every
cell agrees."*

Nothing here launches Fiji, opens the specimen or needs the fixture: every input is a
committed file, so these run on any checkout. `tools/smfret_reference.py` is imported for
`_NOT_COMPARABLE` alone and pulls in nothing outside the standard library — the comparator is
deliberately reader-free, which is the same property that keeps this module portable.
"""
from __future__ import annotations

import csv
import json
import pathlib
import re
import sys

import pytest

REF = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder" / "smfret-reference"

sys.path.insert(0, str(REF.parent.parent.parent / "tools"))
import smfret_reference as sr                                   # noqa: E402  the comparator


def _read_tsv(path):
    rows = path.read_text(encoding="utf-8").splitlines()
    header = rows[0].split("\t")
    return [dict(zip(header, r.split("\t"))) for r in rows[1:] if r]


def _tsv(name):
    return _read_tsv(REF / name)


def _keyed(name):
    return {r["key"]: r["value"] for r in _tsv(name)}


def _quantiser_rows():
    """`traces-quantiser.tsv` — one level up, in `docs/wayfinder/` rather than in the run.

    It is a reading of ij1 and `java.lang.Math` rather than a product of #79's run, so it sits
    with the other measured references and not with the plugin's own outputs — the same split
    every `*-reference.tsv` in that directory is on.
    """
    return _read_tsv(REF.parent / "traces-quantiser.tsv")


def _quantiser_env():
    return {r["key"]: r["value"]
            for r in _read_tsv(REF.parent / "traces-quantiser-env.tsv")}


def _manifest():
    """The manifest keyed by suffix, which is how every test that wants one row reads it."""
    return {r["suffix"]: r for r in _tsv("output-manifest.tsv")}


def _hdf5_rows():
    """`hdf5-writer.tsv` — beside `traces-quantiser.tsv` and for its reason.

    It is a reading of JHDF5 rather than a product of #79's run: the specimens
    `tools/hdf5_writer_reference.js` writes carry synthetic data and synthetic run directories,
    so what the table records is what the *writer* does with the plugin's seven calls.
    """
    return _read_tsv(REF.parent / "hdf5-writer.tsv")


def _hdf5_env():
    return {r["key"]: r["value"] for r in _read_tsv(REF.parent / "hdf5-writer-env.tsv")}


def test_the_manifest_holds_all_fifteen_outputs_across_the_three_stages():
    """Five, six and four — and the seven diagnostics are counted separately.

    The stage split is the load-bearing part: a manifest that lost a stage-3 row would
    still look complete, because 15 is the only number the runbook states in prose.
    """
    rows = _tsv("output-manifest.tsv")
    assert len(rows) == 15
    per_stage = {s: sum(r["stage"] == s for r in rows) for s in ("1", "2", "3")}
    assert per_stage == {"1": 5, "2": 6, "3": 4}
    diagnostics = [r for r in rows if r["kept_because"] == "diagnostic_mode"]
    assert len(diagnostics) == 7, (
        "seven files exist only because `diagnostic_mode = true` is hard-coded")


def test_exactly_two_digests_are_machine_specific_and_they_are_named():
    """The `portable` column is what stops a later comparison blaming the port.

    Both offenders embed absolute paths, so their bytes move with the run directory. Naming
    them here means a red row on either one is read as a filesystem fact rather than as a
    divergence — and if a *third* file ever starts embedding a path, this is what says so.
    """
    rows = _tsv("output-manifest.tsv")
    unportable = sorted(r["suffix"] for r in rows if r["portable"] == "no")
    assert unportable == [".h5", "_spotf_finding.json"]
    assert sum(r["portable"] == "yes" for r in rows) == 13


def test_every_digest_is_a_sha256_and_no_two_outputs_are_the_same_bytes():
    """A duplicated digest would mean two stages wrote the same file, or the tool did."""
    rows = _tsv("output-manifest.tsv")
    for r in rows:
        assert re.fullmatch(r"[0-9a-f]{64}", r["sha256"]), r["suffix"]
        assert int(r["bytes"]) > 0, r["suffix"]
    digests = [r["sha256"] for r in rows]
    assert len(set(digests)) == len(digests)


def test_the_canonical_digest_is_the_raw_one_on_exactly_the_portable_rows():
    """The invariant that says `canonical_sha256` is a *rule* and not a second opinion.

    `_canonicalise` replaces the run directory and touches nothing else, so on a file that
    holds no path it is the identity. The two columns therefore agree on exactly the 13
    portable rows and differ on exactly the 2 unportable ones — asserted both ways, because
    a tool that wrote the raw digest into both columns by mistake would pass the equality
    half alone and quietly give the port two rows it could never fail.
    """
    rows = _tsv("output-manifest.tsv")
    for r in rows:
        assert re.fullmatch(r"[0-9a-f]{64}", r["canonical_sha256"]), r["suffix"]
        same = r["sha256"] == r["canonical_sha256"]
        assert same == (r["portable"] == "yes"), r["suffix"]
    assert sum(r["sha256"] != r["canonical_sha256"] for r in rows) == 2


def test_the_one_canonicalised_artifact_is_the_bytes_its_manifest_row_hashes():
    """The committed file and the column that describes it, joined rather than assumed.

    `hel1_spotf_finding.canonical.json` is the only unportable output committed in any
    form — the `.h5` is 66 KB of binary and carries its canonical digest alone. Hashing
    the artifact here is what stops the two drifting: a later edit to the JSON that nobody
    re-ran the tool for would leave a digest describing bytes that no longer exist, which
    is [ADR 0015](../docs/adr/0015-evidence-for-another-implementation.md)'s thirty-first
    caution in the one place this reference can actually check it.
    """
    import hashlib
    row = next(r for r in _tsv("output-manifest.tsv") if r["suffix"] == "_spotf_finding.json")
    data = REF.joinpath("hel1_spotf_finding.canonical.json").read_bytes()
    assert hashlib.sha256(data).hexdigest() == row["canonical_sha256"]
    assert len(data) < int(row["bytes"]), (
        "canonicalising replaces a path with a shorter token, so the canonical form is a "
        "digest input and not a valid file of its own format")


def test_the_traces_header_layout_agrees_with_its_own_body_length():
    """`writeInt(nFrames)`, `writeShort(nTraces / 2)`, then `nFrames x nTraces` int16.

    Two traces per molecule — donor and acceptor — so the body is
    `frames * molecules * 2 * 2` bytes. This is the arithmetic that says the header was
    *read* rather than transcribed from the runbook's prose.
    """
    h = _keyed("traces-header.tsv")
    frames, molecules = int(h["n_frames_int32_le"]), int(h["molecules_int16_le"])
    assert frames == 30, "the whole stack, which is also backgroundAverageNFrames' default"
    assert int(h["traces"]) == molecules * 2
    assert int(h["body_bytes"]) == frames * molecules * 2 * 2
    assert int(h["body_bytes"]) == int(h["body_expected"])
    assert h["layout_agrees"] == "true"


def test_the_spot_count_agrees_between_the_csv_and_the_traces_header():
    """The stage 2 -> stage 3 join, asserted across two files neither of which knows it.

    `_spotf_spots.csv` is what stage 2 wrote and the `.traces` header is what stage 3
    wrote; they agree on 199 only because the pipeline carried the count. A port that
    finds a different number of spots diverges *here* rather than in a pixel.
    """
    with REF.joinpath("hel1_spotf_spots.csv").open(newline="", encoding="utf-8") as fh:
        spots = list(csv.DictReader(fh))
    assert list(spots[0]) == ["x", "y", "snr", "prominence"]
    assert len(spots) == int(_keyed("traces-header.tsv")["molecules_int16_le"]) == 199


def test_the_quantiser_reference_covers_both_boundaries_it_was_taken_for():
    """`traces-quantiser.tsv`'s own shape — the file the port's `.traces` bytes are judged by.

    [#136](https://github.com/aseeber/PyFiji/issues/136) took it under `jjs` because
    `measureTimeTraces` reaches two Java behaviours nothing else in this reference had measured:
    `ImageProcessor.getValue`'s bounds rule and `(short) Math.round`'s. Neither is PyFiji's to
    implement — the consumer is the port — so what this suite can assert is that the file still
    separates the readings it was taken to separate. A reference that quietly lost its tie rows
    would still report that every cell agrees.
    """
    rows = _quantiser_rows()
    assert {r["group"] for r in rows} == {"round", "short", "getvalue", "getpixel"}
    env = _quantiser_env()
    assert env["getValue.declaredBy"] == "ij.process.ImageProcessor"
    assert env["getValue.overriddenByFloatProcessor"] == "false", (
        "one declaring class is what licenses the port's single bounds arm")
    assert len(rows) == int(env["rows"])

    by_group = {}
    for r in rows:
        by_group.setdefault(r["group"], {})[r["input"]] = r["output"]

    # Half-up, both sides of zero: a half-to-even reading answers 0 and -2 here.
    assert by_group["round"]["-0.5"] == "0" and by_group["round"]["-1.5"] == "-1"
    # Java 7's fix. `floor(a + 0.5)` answers 1.
    assert by_group["round"]["0.49999999999999994"] == "0"
    # The `(short)` narrowing wraps: a clamping reading answers 32767.
    assert by_group["short"]["32767.5"] == "-32768"
    # The two accessors' bounds rules, which are the whole reason `getpixel` is in the file.
    assert by_group["getvalue"]["right/3,1"] == "nan"
    assert by_group["getpixel"]["right/3,1"] == "0"


def test_the_quantisers_accessor_rows_are_the_same_on_all_four_processors():
    """One declared method, so the bounds rule cannot vary by type — asserted, not assumed.

    The `getvalue` group repeats every coordinate across `byte`, `short`, `float` and `rgb`
    precisely so that the claim above is checkable from the rows and not only from the env
    file's reflection. `12` was chosen because it is exactly representable in all four,
    luminance included.
    """
    rows = [r for r in _quantiser_rows() if r["group"] == "getvalue"]
    per_type = {}
    for r in rows:
        per_type.setdefault(r["subject"], {})[r["input"]] = r["output"]
    assert set(per_type) == {"byte", "short", "float", "rgb"}
    answers = list(per_type.values())
    assert all(a == answers[0] for a in answers[1:]), per_type
    assert answers[0] == {"inside/1,1": "12.0", "left/-1,1": "nan", "above/1,-1": "nan",
                          "right/3,1": "nan", "below/1,2": "nan"}


def test_the_hdf5_writer_reference_names_all_seven_datasets_and_the_writers_own_group():
    """`hdf5-writer.tsv`'s shape — and `spots` is the dataset every document before #137 missed.

    [#120](https://github.com/aseeber/PyFiji/issues/120) read the `.h5`'s bytes looking for the
    fields that carry a path and described the rest as *"everything else"*, so `spots` — the
    199x4 double matrix, the same numbers `hel1_spotf_spots.csv` holds — was never named. Seven
    datasets, plus a `__DATA_TYPES__` group that JHDF5 writes into every file it opens and
    `saveToHDF5File` never asks for.

    The two matrix families are checked here because they are the two properties h5py's defaults
    would get wrong: chunking on the matrices, and a `spots` that is `double` where both trace
    matrices are `float`.
    """
    rows = _hdf5_rows()
    env = _hdf5_env()
    assert len(rows) == int(env["rows"])
    assert {r["group"] for r in rows} == {"dataset", "committed", "container", "canonical"}

    entries = {r["subject"] for r in rows if r["group"] == "dataset" and r["property"] == "order"}
    assert entries == {"__DATA_TYPES__", "spot-json-file", "background-average-n-frames",
                       "spot-json-file-contents", "spots-fields", "spots",
                       "target-traces", "source-traces"}
    assert len(entries) == int(env["specimen_entries"]) == 8

    props = {}
    for r in rows:
        if r["group"] == "dataset":
            props.setdefault(r["subject"], {})[r["property"]] = r["value"]
    assert props["spots"]["dtype"] == "<f8"
    assert props["target-traces"]["dtype"] == props["source-traces"]["dtype"] == "<f4"
    for name in ("spots", "target-traces", "source-traces"):
        assert props[name]["layout"] == "chunked" and props[name]["chunk"] == "3x4"
    for name in ("spot-json-file", "spot-json-file-contents", "spots-fields"):
        assert props[name]["strpad"] == "nullpad" and props[name]["cset"] == "ascii"


def test_the_h5s_canonical_digest_is_only_comparable_at_one_path_length():
    """The measurement that took a bar away, and the two specimens that separate the cases.

    `the-bar.md` §3's rule replaces the run directory with `<run>`, which is **shorter than what
    it replaces**. That is sound on the finding JSON and not on the `.h5`, because an `.h5`
    records its own object sizes and offsets: `pathlen_a` and `pathlen_c` hold different
    directories of the same length and canonicalise identically, and `pathlen_b` is one character
    longer and does not. #79's run directory is redacted, so the manifest's row for this file is
    a digest nothing can aim at.

    Asserted from the digests as well as from the env's two verdicts, so a survey that wrote the
    verdicts by hand could not pass this on its own summary.
    """
    digests = {}
    lengths = {}
    for r in _hdf5_rows():
        if r["group"] != "canonical":
            continue
        if r["property"] == "canonical_sha256":
            digests[r["subject"]] = r["value"]
        if r["property"] == "run_chars":
            lengths[r["subject"]] = int(r["value"])

    assert lengths == {"pathlen_a": 10, "pathlen_c": 10, "pathlen_b": 11}
    assert digests["pathlen_a"] == digests["pathlen_c"], (
        "same-length run directories must agree, or the rule is not even that")
    assert digests["pathlen_a"] != digests["pathlen_b"]

    env = _hdf5_env()
    assert env["canonical_survives_same_length"] == "yes"
    assert env["canonical_survives_one_more_char"] == "no"


def test_the_comparator_names_the_h5s_kind_of_red_rather_than_showing_a_digest():
    """`_NOT_COMPARABLE` — the one row where a bare digest would be a bar nobody can clear.

    `the-bar.md` §4 puts the structural tier's whole value on the **failure** path: a row that
    says `fail` and shows two digests is unreadable, and here it would also be misleading, since
    no writer can match it. Kept as a `fail` rather than dropped — a row nobody sees is worse
    than a row that explains itself — and it is the `.h5` alone, because the other unportable
    output is text.
    """
    assert set(sr._NOT_COMPARABLE) == {".h5"}
    reason = sr._NOT_COMPARABLE[".h5"]
    assert "length-changing" in reason and "hdf5-writer.tsv" in reason
    assert ".h5" in {suffix for _stage, suffix, _why in sr.MANIFEST}
    assert _manifest()[".h5"]["portable"] == "no"


def test_the_affine_fits_target_points_are_the_landmarks_the_dimensions_predict():
    """The half of stage 1's output that IS derivable, so the other half is trustworthy.

    The channel split is the left and right halves of a 512x512 frame, so each channel is
    256x512; `iw = w/4`, `ih = h/4`, then `(2iw, ih)`, `(iw, 3ih)`, `(3iw, 3ih)`. Deriving
    these from the recorded dimensions and finding them in the file is what says the fit's
    starting point had nothing random in it — which is what makes the *source* points, the
    one thing in this reference no reading of ij1 could predict, a reproducible measurement
    rather than one run's luck.
    """
    fit = json.loads(REF.joinpath("hel1_mapping.json").read_text(encoding="utf-8"))
    w, h = fit["image width"], fit["image height"]
    assert (w, h) == (512, 512)
    iw, ih = (w // 2) // 4, h // 4
    expected = [[2 * iw, ih], [iw, 3 * ih], [3 * iw, 3 * ih]]
    assert [[int(x), int(y)] for x, y in fit["target points"][:3]] == expected

    # And the source points are a real fit: close to the targets, but not equal to them.
    source = fit["source points"][:3]
    assert source != fit["target points"][:3], "a fit that returned the landmarks is no fit"
    for (sx, sy), (tx, ty) in zip(source, expected):
        assert abs(sx - tx) < 10 and abs(sy - ty) < 10, (
            "the fit should be a small correction, not a different image")


def test_the_canonical_finding_json_carries_the_parameters_and_no_paths():
    """The canonical copy is what the manifest's `canonical_sha256` is a digest **of**.

    It used to be re-dumped `sort_keys=True`, which made it diffable and made it evidence
    of the file's *shape* only. [#120](https://github.com/aseeber/PyFiji/issues/120) made
    the bar bytes, so the key order became a byte the port has to reproduce — arbitrary,
    Jackson's, meaning nothing, and no less a byte for that — and a sorted copy was the
    only record of this file and did not preserve it.

    Its five path-valued keys are kept, with `<run>` in place of the directory, because
    *which* keys carry paths is itself the finding that made two digests unportable.
    """
    text = REF.joinpath("hel1_spotf_finding.canonical.json").read_text(encoding="utf-8")
    assert not re.search(r"[A-Za-z]:\\|/Users/|AppData", text), "a path survived redaction"
    obj = json.loads(text)
    assert list(obj)[0] == "spot threshold", (
        "the canonical copy keeps the plugin's own key order; sorted would start at "
        "`camera black`, and that difference is the whole reason this file was rewritten")

    # The nine numeric parameters stage 2 was given, back out of its own record.
    assert obj["spot threshold"] == 6.0 and obj["spot tolerance"] == 10.0
    assert obj["spot prominence"] == 1.8 and obj["spot sigma"] == 2.0
    assert obj["camera black"] == 0 and obj["camera gain"] == 1.0
    assert obj["spot spacing"] == 3 and obj["spot margin"] == 4 and obj["edge margin"] == 5
    assert obj["start slice"] == 1 and obj["end slice"] == 30

    pathish = ["root name", "image name", "mapping file", "masks file", "spots file"]
    assert all(obj[k].startswith("<run>") for k in pathish), pathish


def test_the_run_record_says_every_stage_finished_clean_and_in_seconds():
    """Four claims the README makes, each of them a cell rather than prose.

    The `log` cells being **empty** is the one worth asserting: this plugin has 44
    `log.info` sites and none of them reaches `IJ.log`, because they go to SciJava's
    `LogService`. An empty column that nobody asserted would read as an instrument that
    failed rather than as a finding about where a plugin's output goes.
    """
    r = _keyed("run.tsv")
    assert r["DONE"] == "1", "a partial run must not be read as a complete reference"
    assert r["ij.version"].startswith("1.54p")
    for n in ("1", "2", "3"):
        assert r[f"stage{n}.status"] == "ok"
        assert r[f"stage{n}.dialogs"] == "none", "the AFK door opened no dialog"
        assert r[f"stage{n}.exception_window"] == "none"
        assert r[f"stage{n}.error"] == ""
        assert r[f"stage{n}.log"] == "", "LogService, not IJ.log — see the README"
        assert 0 < int(r[f"stage{n}.wall_ms"]) < 60_000, "seconds, not minutes"
    assert r["windowListener.removed"] == "1", (
        "ij1's own listener, removed — halt(0) is no defence against it")


def test_the_run_record_spells_all_eighteen_user_parameters():
    """The ticket asked for every value used, *including the ones nobody changes*.

    Counted off the `params` cells rather than trusted: 3 + 13 + 2, which is also what the
    probe measured against the jar's own `CommandInfo` (25 fields, 7 injected services).
    """
    r = _keyed("run.tsv")
    counts = {n: len(r[f"stage{n}.params"].split()) for n in ("1", "2", "3")}
    assert counts == {"1": 3, "2": 13, "3": 2}
    assert sum(counts.values()) == 18


@pytest.mark.parametrize("name", [
    "run.tsv", "output-manifest.tsv", "traces-header.tsv",
    "hel1_mapping.json", "hel1_spotf_spots.csv", "hel1_spotf_finding.canonical.json",
    "README.md",
])
def test_nothing_in_the_committed_reference_names_a_machine(name):
    """`tools/redaction_sweep.py` owns the repo; this owns the directory it can name.

    Cheap and deliberately redundant — the sweep's surface is everything that would go into
    a commit, but a reference built from someone's run directory is where a leak is *most*
    likely, so it gets its own assertion at the point the files are produced.
    """
    text = REF.joinpath(name).read_text(encoding="utf-8")
    assert not re.search(r"[A-Za-z]:\\|/Users/|AppData", text), name
