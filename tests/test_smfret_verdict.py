"""The bar a port clears, and the committed table that says it cleared it.

[#126](https://github.com/aseeber/PyFiji/issues/126) builds
[#120](https://github.com/aseeber/PyFiji/issues/120)'s answer: each stage judged against the
reference's own outputs, structural before bytes, with the affine fit — the one output with no
bytes to compare — judged in spots instead.

**What this file can and cannot assert, stated first because the distinction is the whole
design.** A port run directory and `hel1.tif` are both absent from a checkout, so the
comparison cannot run here and `docs/wayfinder/smfret-verdict.tsv` is committed evidence
rather than a live result. Asserting that it says everything passed is
[ADR 0015](../docs/adr/0015-evidence-for-another-implementation.md)'s thirty-first caution
exactly — it confirms the table says what it says. The corroboration is re-running
`tools/smfret_reference.py --compare`, which is pure Python over a directory rather than a
Fiji launch, and `smfret-verdict-env.tsv` carries the date so the table's age is visible.

**So the load-bearing tests here are the other two kinds**, and both run on committed data:

* The **fit recovery and the crossing counter** are re-derived against
  `affine-fit-python.tsv`, which records four candidate fits and what #120 measured each of
  them at. Reproducing 199 / 9 / 11 / 11 from the candidates' own reported landmarks is what
  says the bar's arithmetic is the arithmetic that was measured, rather than a second
  implementation that happens to agree with the reference on the reference.
* The **comparison fails when it should**. Three synthetic directories, each with exactly one
  thing wrong, each flipping exactly the rows it should and no others — because a comparison
  that only ever passes is indistinguishable from one that cannot fail.
"""
from __future__ import annotations

import hashlib
import io
import json
import pathlib
import re
import struct
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
REF = ROOT / "docs" / "wayfinder" / "smfret-reference"
WAY = ROOT / "docs" / "wayfinder"

sys.path.insert(0, str(ROOT / "tools"))
import smfret_reference as sr                                    # noqa: E402


def _tsv(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:] if line]


def _env():
    return {r["key"]: r["value"] for r in _tsv(WAY / "smfret-verdict-env.tsv")}


def _verdict():
    return _tsv(WAY / "smfret-verdict.tsv")


# =============================================================================================
# The committed table — what it says, and the shape that makes "it says pass" mean something
# =============================================================================================

def test_the_verdict_table_says_every_row_passed():
    """The claim map #77's destination makes, in the one artifact this repository holds.

    The destination is *"with its outputs compared against the Java plugin's"*. That is a
    claim, and without a committed verdict the map would end with nothing here showing it was
    ever true. This assertion is the whole of what the suite can carry — see the module
    docstring on why that is a caution rather than a proof.
    """
    rows = _verdict()
    assert rows, "the verdict table is empty"
    bad = [r for r in rows if r["verdict"] != "pass"]
    assert not bad, [f"{r['stage']} {r['tier']} {r['subject']}: {r['actual']}" for r in bad]


def test_the_table_holds_both_tiers_for_every_stage_and_the_fit_tier_once():
    """A table that quietly lost a tier would still report every row it kept agreeing.

    `measuring.md`'s rule from #86, applied to a verdict rather than to a reference: the
    shape is part of the evidence. Structural is 8 rows and not 3 because two of them are
    the `.traces` header's own arithmetic and the cross-file count, and `fit` is exactly one
    because `_mapping.json` is the only output with no bytes to compare.
    """
    rows = _verdict()
    assert len(rows) == 23
    per_stage_tier = {}
    for r in rows:
        per_stage_tier.setdefault((r["stage"], r["tier"]), 0)
        per_stage_tier[(r["stage"], r["tier"])] += 1
    assert per_stage_tier == {
        ("1", "structural"): 2, ("1", "bytes"): 4, ("1", "fit"): 1,
        ("2", "structural"): 2, ("2", "bytes"): 6,
        ("3", "structural"): 4, ("3", "bytes"): 4,
    }
    assert sum(r["tier"] == "bytes" for r in rows) == 14, (
        "fourteen of the fifteen outputs are judged by digest; the fit is the fifteenth")


def test_structural_comes_before_bytes_within_every_stage():
    """#120 §4's order, which is about the failure path and not about correctness.

    A port producing 198 molecules fails two opaque digests on a 23 KB and a 65 KB file and
    neither says the word `198`. Reading structural first is what turns that into a sentence.
    """
    order = {"structural": 0, "bytes": 1, "fit": 2}
    seen = [(int(r["stage"]), order[r["tier"]]) for r in _verdict()]
    assert seen == sorted(seen)


def test_every_bytes_row_expects_the_manifest_s_own_canonical_digest():
    """The verdict cannot drift from the reference it claims to be a verdict against.

    Each `expected` cell is copied from `output-manifest.tsv` at compare time, so this pairs
    the two files back up: a manifest re-taken without re-running `--compare` leaves a table
    asserting digests that are no longer the reference's, and this is what says so.
    """
    manifest = {r["suffix"]: r["canonical_sha256"] for r in _tsv(REF / "output-manifest.tsv")}
    byte_rows = [r for r in _verdict() if r["tier"] == "bytes"]
    assert sorted(r["subject"] for r in byte_rows) == sorted(
        s for s in manifest if s != "_mapping.json")
    for r in byte_rows:
        assert r["expected"] == manifest[r["subject"]], r["subject"]
        assert r["actual"] == r["expected"], r["subject"]


def test_the_env_file_pins_the_manifest_and_dates_the_table():
    """An unfalsifiable table should at least carry its own age and its own subject.

    `reference_manifest_sha256` is the stronger half: it makes an edited manifest visible
    here even if every digest in the verdict still happens to line up.
    """
    env = _env()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", env["produced"]), env["produced"]
    assert env["reference_manifest_sha256"] == hashlib.sha256(
        (REF / "output-manifest.tsv").read_bytes()).hexdigest()
    assert int(env["fit_bar"]) == sr.FIT_BAR == 188
    assert int(env["rows"]) == len(_verdict()) == int(env["pass"])
    assert env["compared"] != "unlabelled", (
        "the tool cannot tell what wrote a directory of outputs, so the operator says")


def test_the_committed_table_is_the_reference_judged_against_itself():
    """Which is the arm's own unit test, and the reason it was runnable before the port.

    Pointing `--compare` at the reference run separates *the comparison is wrong* from *the
    port is wrong* — a distinction a first red run against a real port would not otherwise
    have. It also marks the table's limit honestly: the `fit` row reads **199 of 199**,
    because a map compared with itself puts every spot on its own pixel. That row is a
    tautology here and the crossing tests below are what actually exercise it.
    """
    fit = next(r for r in _verdict() if r["tier"] == "fit")
    assert fit["actual"] == "199 of 199"
    assert "the reference run" in _env()["compared"]


# =============================================================================================
# The fit's bar — re-derived from committed data, because this is the arithmetic that moves
# =============================================================================================

def _candidates():
    """The five candidate fits, as their own reported landmark triples.

    Four libraries #84 measured, plus **the port's own answer** — read off the
    `_mapping.json` a stage 1 run wrote and put in the same table by
    [#130](https://github.com/aseeber/PyFiji/issues/130). That is what brings the port's fit
    under this file's arithmetic on a checkout with nothing installed and no port present:
    the row is committed, so the bar is applied to it here rather than only where it ran.
    """
    rows = _tsv(WAY / "affine-fit-python.tsv")
    return {r["subject"]: [[float(v) for v in p.split(",")] for p in r["value"].split()]
            for r in rows if r["key"] == "recovered_source_points"}


def _reference_mapping():
    return json.loads((REF / "hel1_mapping.json").read_text(encoding="utf-8"))


def test_the_recovery_reproduces_turbo_regs_own_matrix():
    """Three correspondences determine an affine exactly, so `M` is recoverable from the file.

    `affine-fit-python.tsv` recorded `M0`/`M1` from a `numpy` solve; `affine_from_mapping` is
    Cramer's rule in plain Python. Two things separate them and neither is interesting: the
    committed cells are printed to **12 significant figures**, and the two solves differ in
    the last place of a double. So the comparison is relative at that precision — tighter
    would be asserting on the printf format, looser would not notice a transposed row.

    The agreement is what lets the bar be computed by a tool with **no** third-party import,
    which matters because the bar is what a port is judged by.
    """
    rows = {r["key"]: r["value"] for r in _tsv(WAY / "affine-fit-python.tsv")
            if r["subject"] == "turboreg"}
    want = [[float(v) for v in rows[k].split()] for k in ("M0", "M1")]
    got = sr.affine_from_mapping(_reference_mapping())
    for w, g in zip(want, got):
        for a, b in zip(w, g):
            assert abs(a - b) <= 1e-11 * max(abs(a), 1e-4), (w, g)


@pytest.mark.parametrize("candidate,crossings", [
    ("SimpleITK.MeanSquares+affine", 11),
    ("cv2.findTransformECC(AFFINE)", 11),
    ("scipy.least_squares(lm)+pyramid", 9),
    ("skimage.AffineTransform.estimate", 199),
    ("the port's _mapping.json", 11),
])
def test_the_crossing_counter_reproduces_what_120_measured(candidate, crossings):
    """The bar's arithmetic, re-derived from each candidate's own reported landmarks.

    This is the discriminating test in the file. #120's finding was that displacement in px
    has **no** predictive power over this number while reading as a league table —
    `SimpleITK` and `cv2` are 66% apart in px and tie exactly here, and the worst candidate
    on px is the best here. A counter that quietly measured something else would have to
    reproduce four numbers that are not ordered like anything else in the reference.

    The fifth row is the port's, and its 11 is the same 11: #130 took #84's recommendation on
    #84's own recipe, so the port sits on the `cv2` row rather than beside it. That is a
    check and not a duplicate — the day the port's number stops matching the library's, the
    port has drifted from the candidate it was chosen as.
    """
    reference = _reference_mapping()
    candidate_map = sr.affine_from_mapping(
        {"target points": reference["target points"], "source points": _candidates()[candidate]})
    spots = sr.reference_spots()
    assert len(spots) == 199
    agree = sr.spots_on_the_same_int(spots, candidate_map, sr.affine_from_mapping(reference))
    assert len(spots) - agree == crossings


def test_the_bar_admits_the_serious_candidates_and_the_port_and_rejects_the_fourth():
    """188 is measured and discriminating, which is the pair of properties a bar needs.

    Every fit that reads pixels clears it — two of them by exactly nothing, which is where
    the number came from — and `skimage.AffineTransform.estimate`, which is not a fit at all
    but the identity written back out, fails at zero. A bar no candidate could fail would
    have been a bar about nothing.

    **The port clears it by nothing, and that is the shape of the answer rather than a near
    miss.** The bar was measured from `cv2`, [#130](https://github.com/aseeber/PyFiji/issues/130)
    took `cv2`, so 188 is arithmetic. What it costs is margin: an OpenCV whose ECC converges
    a little differently puts stage 1 under the bar, and the finding then is about how tight
    188 is on one specimen rather than about the port.
    """
    reference = _reference_mapping()
    spots = sr.reference_spots()
    ref_map = sr.affine_from_mapping(reference)
    scores = {
        name: sr.spots_on_the_same_int(spots, sr.affine_from_mapping(
            {"target points": reference["target points"], "source points": pts}), ref_map)
        for name, pts in _candidates().items()}
    clears = {name for name, agree in scores.items() if agree >= sr.FIT_BAR}
    assert clears == {"SimpleITK.MeanSquares+affine", "cv2.findTransformECC(AFFINE)",
                      "scipy.least_squares(lm)+pyramid", "the port's _mapping.json"}
    assert scores["skimage.AffineTransform.estimate"] == 0
    assert scores["the port's _mapping.json"] == sr.FIT_BAR


# =============================================================================================
# The comparison fails when it should — one thing wrong per directory, one set of rows red
# =============================================================================================

def _rows(port):
    """`compare` over a directory; nothing is written."""
    return sr.compare(pathlib.Path(port), out=io.StringIO())


def _one(rows, tier, subject):
    """The single row for a tier and subject — `files` is deliberately not reachable here.

    Three stages each have a `files` row, so a lookup keyed on (tier, subject) alone would
    silently return one of them. Asserting uniqueness is cheaper than remembering that.
    """
    found = [r for r in rows if (r[1], r[2]) == (tier, subject)]
    assert len(found) == 1, (tier, subject, len(found))
    return found[0]


def _write_traces(path, frames=30, molecules=199, fill=b"\0"):
    body = fill * (frames * molecules * 4)
    path.write_bytes(struct.pack("<ih", frames, molecules) + body)


def _write_spots(path, n):
    lines = ["x,y,snr,prominence"] + [f"{i},{i},1.0,1.0" for i in range(n)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_an_empty_directory_is_missing_rather_than_passing(tmp_path):
    """The failure mode that would matter most: nothing there, and nothing said about it.

    Every row must be accounted for, so a port that wrote no files cannot produce a table
    whose only content is silence. The three `files` rows read `fail` rather than `missing`
    because a stage's output list is a thing that was checked and came up short — the file
    that would have been missing is the list itself, and there is no such file.
    """
    rows = _rows(tmp_path)
    assert len(rows) == 23
    assert not [r for r in rows if r[3] == "pass"]
    assert sum(r[3] == "fail" for r in rows) == 3
    assert all(r[2] == "files" for r in rows if r[3] == "fail")
    for r in rows:
        if r[2] == "files":
            assert r[5].startswith("0 files (missing "), r
    # The tier order is `compare`'s and not the committed table's, so assert it here too:
    # a table that was written in the right order by luck is not the same fact.
    order = {"structural": 0, "bytes": 1, "fit": 2}
    seen = [(r[0], order[r[1]]) for r in rows]
    assert seen == sorted(seen)


def test_a_wrong_molecule_count_is_caught_structurally_and_by_the_port_s_own_two_files(tmp_path):
    """#120 §4's whole argument, as a specimen: 198 molecules, and something says `198`.

    The cross-file row is the one that survives data the reference has never seen — 199 is
    recorded twice in two files neither of which knows the other, so the port is checked
    against *itself* here and not only against this specimen.
    """
    _write_spots(tmp_path / "hel1_spotf_spots.csv", 198)
    _write_traces(tmp_path / "hel1.traces", molecules=199)
    rows = _rows(tmp_path)
    assert _one(rows, "structural", "_spotf_spots.csv")[3] == "fail"
    assert "x198" in _one(rows, "structural", "_spotf_spots.csv")[5]
    cross = _one(rows, "structural", "_spotf_spots.csv vs .traces")
    assert cross[3] == "fail" and cross[5] == "198 == 199"
    # And the reverse: the reference's count in the CSV, a short `.traces`, still caught.
    _write_spots(tmp_path / "hel1_spotf_spots.csv", 199)
    _write_traces(tmp_path / "hel1.traces", molecules=198)
    again = _rows(tmp_path)
    assert _one(again, "structural", ".traces")[3] == "fail"
    reverse = _one(again, "structural", "_spotf_spots.csv vs .traces")
    assert (reverse[3], reverse[5]) == ("fail", "199 == 198"), (
        "the row compares the port's two files to each other; a check that compared either "
        "of them to the reference's 199 would call this pass")
    assert _one(again, "structural", ".traces body")[3] == "pass", (
        "a self-consistent 198 passes its own arithmetic — which is why the reference "
        "comparison is a separate row from the file's internal one")


def test_bytes_are_judged_even_where_the_structure_is_right(tmp_path):
    """A `.traces` with the reference's exact header and 23 880 bytes of zeroes.

    Every structural row about it passes. The digest is what catches it, which is the other
    half of the two-tier argument: neither tier subsumes the other.
    """
    _write_traces(tmp_path / "hel1.traces")
    rows = _rows(tmp_path)
    assert _one(rows, "structural", ".traces")[3] == "pass"
    assert _one(rows, "structural", ".traces body")[3] == "pass"
    digest = _one(rows, "bytes", ".traces")
    assert digest[3] == "fail" and digest[5] != digest[4]


def test_a_shifted_fit_fails_the_spot_bar_while_its_structure_stays_clean(tmp_path):
    """One pixel of translation, which no structural check can see and no digest is taken of.

    The target landmarks are derivable from the dimensions, so they are untouched and the
    structural row passes — exactly the case #120 built the third tier for.
    """
    mapping = _reference_mapping()
    mapping["source points"] = [[x + 1.0, y] for x, y in mapping["source points"]]
    (tmp_path / "hel1_mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
    rows = _rows(tmp_path)
    assert _one(rows, "structural", "_mapping.json")[3] == "pass"
    fit = _one(rows, "fit", "_mapping.json")
    assert fit[3] == "fail"
    assert int(fit[5].split()[0]) < sr.FIT_BAR


def test_a_candidate_sitting_exactly_on_the_bar_passes(tmp_path):
    """188 is where `cv2` and `SimpleITK` land, so the bar's comparator is at its boundary.

    #120 chose the floor of what the serious candidates score rather than a round number, so
    *at* the bar is the case the port most plausibly arrives in — and a `>` where a `>=`
    belongs would reject the fit this repository recommends while every other row stayed
    green. This is the specimen that separates the two, run through `compare` rather than
    through the counter, because the comparator is what is being asserted.
    """
    mapping = dict(_reference_mapping())
    mapping["source points"] = _candidates()["cv2.findTransformECC(AFFINE)"]
    (tmp_path / "hel1_mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
    fit = _one(_rows(tmp_path), "fit", "_mapping.json")
    assert fit[5] == f"{sr.FIT_BAR} of 199", "the specimen must sit exactly on the bar"
    assert fit[3] == "pass"


def test_wrong_dimensions_fail_the_structural_row_the_landmarks_share(tmp_path):
    """`image width`/`image height` and the target landmarks are one cell, so both are pinned.

    The targets are `(2iw, ih)`, `(iw, 3ih)`, `(3iw, 3ih)` off the dimensions, so a port that
    got the channel split wrong writes a self-consistent file whose every number is wrong
    together. Comparing the pair to the reference's is what catches that; the fit tier could
    not, because it recovers a map from whatever correspondences it is given.
    """
    mapping = dict(_reference_mapping())
    mapping["image width"], mapping["image height"] = 256, 256
    (tmp_path / "hel1_mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
    row = _one(_rows(tmp_path), "structural", "_mapping.json")
    assert row[3] == "fail"
    assert row[4].startswith("512x512") and row[5].startswith("256x256")


def test_an_unportable_output_passes_once_its_own_run_directory_is_canonicalised(tmp_path):
    """The canonicalisation round trip, through `--compare`, on committed bytes.

    `hel1_spotf_finding.canonical.json` is the reference's finding JSON with the run
    directory replaced by `<run>`. Putting a *different* directory back in — JSON-escaped,
    which is the spelling Jackson wrote — is what a port running elsewhere produces, and the
    digest must still land on the manifest's `canonical_sha256`. Without this, every bytes
    row in the suite is over a path-free file and `_canonicalise` could be a no-op unnoticed;
    with it, the two rows #120 built the rule for are the ones being exercised.
    """
    canonical = (REF / "hel1_spotf_finding.canonical.json").read_text(encoding="utf-8")
    elsewhere = canonical.replace("<run>", str(tmp_path).replace("\\", "\\\\"))
    assert elsewhere != canonical, "tmp_path must supply a directory to put back"
    (tmp_path / "hel1_spotf_finding.json").write_text(elsewhere, encoding="utf-8")
    row = _one(_rows(tmp_path), "bytes", "_spotf_finding.json")
    assert row[3] == "pass", row
    assert row[4] == {r["suffix"]: r["canonical_sha256"]
                      for r in _tsv(REF / "output-manifest.tsv")}["_spotf_finding.json"]


def test_a_directory_the_outputs_were_not_written_into_is_named_as_such(tmp_path):
    """The one failure that is about the operator rather than about the port.

    `--compare` canonicalises with the directory it was handed, so pointing it at a *copy*
    of an unportable output leaves the original path in the bytes. That is not a divergence
    and must not read as one — `_PATHISH` catches it and the row says which question to ask.
    """
    (tmp_path / "hel1_spotf_finding.json").write_bytes(
        b'{"masks file":"C:\\\\somewhere\\\\else\\\\hel1_spotf_masks.tif"}')
    row = _one(_rows(tmp_path), "bytes", "_spotf_finding.json")
    assert row[3] == "fail"
    assert "path survived canonicalising" in row[5]


def test_nothing_in_the_committed_verdict_names_a_machine():
    """A verdict is built from somebody's run directory, so it gets the sweep's rule too."""
    for name in ("smfret-verdict.tsv", "smfret-verdict-env.tsv"):
        text = WAY.joinpath(name).read_text(encoding="utf-8")
        assert not re.search(r"[A-Za-z]:\\|/Users/|AppData", text), name
