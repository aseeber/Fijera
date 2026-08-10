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


def _env(name="smfret-verdict-env.tsv"):
    return {r["key"]: r["value"] for r in _tsv(WAY / name)}


def _verdict(name="smfret-verdict.tsv"):
    return _tsv(WAY / name)


# =============================================================================================
# The committed tables — every row against the prediction committed before the round was run
# =============================================================================================

@pytest.mark.parametrize("table,env", [
    ("smfret-verdict.tsv", "smfret-verdict-env.tsv"),
    ("smfret-smoke.tsv", "smfret-smoke-env.tsv"),
])
def test_every_row_agrees_with_its_committed_prediction(table, env):
    """#127's definition of done, restated — and it is what both committed tables carry.

    The old form was *"`pass` on all 23 rows"*, which two rows of the bar and twelve of the
    witness can never satisfy. Stated as a value, a criterion like that makes those rows
    **unreachable rather than unmet**, and the pressure then lands on the criterion instead of on
    the port. Stated as agreement it stays falsifiable in both directions, which is `sr.agrees`.

    The destination map #77 named is *"with its outputs compared against the Java plugin's"*.
    That is a claim, and without a committed table the map would end with nothing here showing it
    was ever true. What the suite can carry is still only that the table says what it says —
    ADR 0015's thirty-first caution, for the fourth time in this effort — and the corroboration
    is re-running both halves of the round, which is what `smfret_port_run.py` is committed for.
    """
    rows = _verdict(table)
    assert rows, f"{table} is empty"
    off = [r for r in rows if not sr.agrees(r["verdict"], r["predicted"])]
    assert not off, [f"{r['stage']} {r['tier']} {r['subject']}: says {r['verdict']}, "
                     f"predicted {r['predicted']}" for r in off]
    assert int(_env(env)["agree"]) == len(rows)


def test_the_verdicts_three_licensed_reds_are_the_measured_ones_and_the_count_is_a_ratchet():
    """21 of 23 was the sentence #138 specified; 20 of 23 is what the measurement says.

    Pinned against `sr.PER_STAGE.predictions` rather than restated, so the table and the code
    cannot drift — and pinned at **three**, so closing one of them is a deliberate commit and
    opening a fourth needs the measurement and the citation these three paid.
    """
    rows = _verdict()
    licensed = {(int(r["stage"]), r["tier"], r["subject"]): r["predicted"]
                for r in rows if r["predicted"] != "pass"}
    assert licensed == {key: p.verdict for key, p in sr.PER_STAGE.predictions.items()}
    assert len(licensed) == 3
    assert int(_env()["predicted_not_pass"]) == 3
    assert sum(r["verdict"] == "pass" for r in rows) == 20


def test_the_smoke_tables_twelve_reds_are_the_witness_and_two_carry_the_bars_licenses():
    """The second artifact #139 asked for, and the reason it cannot be the first one.

    A 23-row table assembled from three per-stage runs claims the port reproduces the reference
    while the pipeline was never run whole. This table is the run that was: every stage read what
    the last one wrote, from `hel1.tif`. Ten of its `bytes` rows are red for one measured cause,
    and the two the bar also licenses arrive with the same names.
    """
    rows = _verdict("smfret-smoke.tsv")
    assert len(rows) == 23
    kinds = {}
    for r in rows:
        if r["predicted"] != "pass":
            kinds.setdefault(r["predicted"], []).append(r["subject"])
    assert sorted(kinds) == ["display-rescale", "fit-divergence", "not-comparable"]
    assert len(kinds["fit-divergence"]) == 10
    assert kinds["display-rescale"] == ["_mapping_qc_image.tif"]
    assert kinds["not-comparable"] == [".h5"]
    assert int(_env("smfret-smoke-env.tsv")["predicted_not_pass"]) == 12


def test_the_smoke_run_carried_198_molecules_through_every_seam_it_crossed():
    """What the end-to-end round is *for*, and the rows that say it in words rather than digests.

    §1's argument: an error living only in the seam between two stages — a port writing a mapping
    file the next stage misreads, but writing it self-consistently — passes every per-stage
    digest. The two rows that judge the port against **itself** are what catch that, and they
    have to stay green on a count the reference never produced. 198 is #133's finding: a fit
    inside §2's tolerance changes how many maxima survive four thresholds, by one spot.

    And `_spotf_finding.json` byte-exact is the third half of it: stage 2's record of the eight
    thresholds and five paths it was handed reproduces the reference's digest, so the parameters
    crossed the seam unaltered while the data downstream of them moved.
    """
    rows = {(r["tier"], r["subject"]): r for r in _verdict("smfret-smoke.tsv")}
    assert rows[("structural", "_spotf_spots.csv")]["actual"].endswith("x198")
    assert rows[("structural", ".traces")]["actual"] == "30/198/23760b"
    body = rows[("structural", ".traces body")]
    assert (body["verdict"], body["actual"]) == ("pass", "23760b"), (
        "the header's own arithmetic is the port against itself, so 198 is self-consistent")
    cross = rows[("structural", "_spotf_spots.csv vs .traces")]
    assert (cross["verdict"], cross["actual"]) == ("pass", "198 == 198"), (
        "one file's count reached the other, which is the seam this round exists to test")
    assert rows[("bytes", "_spotf_finding.json")]["verdict"] == "pass"


@pytest.mark.parametrize("table", ["smfret-verdict.tsv", "smfret-smoke.tsv"])
def test_the_table_holds_both_tiers_for_every_stage_and_the_fit_tier_once(table):
    """A table that quietly lost a tier would still report every row it kept agreeing.

    `measuring.md`'s rule from #86, applied to a verdict rather than to a reference: the
    shape is part of the evidence. Structural is 8 rows and not 3 because two of them are
    the `.traces` header's own arithmetic and the cross-file count, and `fit` is exactly one
    because `_mapping.json` is the only output with no bytes to compare.
    """
    rows = _verdict(table)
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


@pytest.mark.parametrize("table", ["smfret-verdict.tsv", "smfret-smoke.tsv"])
def test_structural_comes_before_bytes_within_every_stage(table):
    """#120 §4's order, which is about the failure path and not about correctness.

    A port producing 198 molecules fails two opaque digests on a 23 KB and a 65 KB file and
    neither says the word `198`. Reading structural first is what turns that into a sentence —
    and `smfret-smoke.tsv` is where that stopped being hypothetical: its stage 2 reads
    `x,y,snr,prominence x198` two rows above six digests nobody could have read.
    """
    order = {"structural": 0, "bytes": 1, "fit": 2}
    seen = [(int(r["stage"]), order[r["tier"]]) for r in _verdict(table)]
    assert seen == sorted(seen)


@pytest.mark.parametrize("table", ["smfret-verdict.tsv", "smfret-smoke.tsv"])
def test_every_bytes_row_expects_the_manifest_s_own_canonical_digest(table):
    """The verdict cannot drift from the reference it claims to be a verdict against.

    Each `expected` cell is copied from `output-manifest.tsv` at compare time, so this pairs
    the two files back up: a manifest re-taken without re-running `--compare` leaves a table
    asserting digests that are no longer the reference's, and this is what says so.

    `actual` is only required to equal it on the rows predicted `pass`. On the other three the
    two cells differ by construction, and `agrees` is what judges them — asserting equality here
    would be re-stating the bar as a value, which is the thing #138 restated away from.
    """
    manifest = {r["suffix"]: r["canonical_sha256"] for r in _tsv(REF / "output-manifest.tsv")}
    byte_rows = [r for r in _verdict(table) if r["tier"] == "bytes"]
    assert sorted(r["subject"] for r in byte_rows) == sorted(
        s for s in manifest if s != "_mapping.json")
    for r in byte_rows:
        assert r["expected"] == manifest[r["subject"]], r["subject"]
        if r["predicted"] == "pass":
            assert r["actual"] == r["expected"], r["subject"]
        else:
            assert r["actual"] != r["expected"], (
                f"{r['subject']} is predicted {r['predicted']} and its digest matched")


@pytest.mark.parametrize("env", ["smfret-verdict-env.tsv", "smfret-smoke-env.tsv"])
def test_the_env_file_pins_the_manifest_and_dates_the_table(env):
    """An unfalsifiable table should at least carry its own age and its own subject.

    `reference_manifest_sha256` is the stronger half: it makes an edited manifest visible
    here even if every digest in the verdict still happens to line up.
    """
    values = _env(env)
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", values["produced"]), values["produced"]
    assert values["reference_manifest_sha256"] == hashlib.sha256(
        (REF / "output-manifest.tsv").read_bytes()).hexdigest()
    assert int(values["fit_bar"]) == sr.FIT_BAR == 188
    assert int(values["rows"]) == 23 == int(values["agree"])
    assert values["compared"] != "unlabelled", (
        "the tool cannot tell what wrote a directory of outputs, so the operator says")
    assert "port" in values["compared"], (
        "map #77's destination is the port's outputs compared against the Java plugin's, so "
        "the committed tables are the port's and not the reference judged against itself")


def test_the_committed_verdict_is_the_port_over_a_stamped_per_stage_round():
    """Which is the change #138 made, and it costs the table that used to be here.

    `smfret-verdict.tsv` carried #79's own self-comparison until now — 23 rows of `pass`, the
    arm's own unit test, available before any port existed. The predictions are **unconditional**,
    so that table can no longer be committed: pointed at the reference's own directory all three
    licensed rows go green and the both-ways assertion fires. The self-comparison stays the arm's
    own test, run where the reference directory exists, and `the-bar.md` §5 records its result in
    prose. What is committed is the claim the map actually made.

    The `fit` row reading **188 of 199** rather than `199 of 199` is the visible edge of that: a
    map compared with itself puts every spot on its own pixel, and this one is a real fit sitting
    exactly on the bar.
    """
    env = _env()
    assert env["mode"] == "per-stage"
    assert re.fullmatch(r"\d{8}T\d{6}Z-[0-9a-f]{8}", env["round"]), (
        "the round id is the stamp `--compare --per-stage` refused to merge across")
    assert re.fullmatch(r"[0-9a-f]{64}", env["port_sha256"])
    fit = next(r for r in _verdict() if r["tier"] == "fit")
    assert fit["actual"] == f"{sr.FIT_BAR} of 199"


def test_the_smoke_env_records_no_round_stamp_because_one_run_cannot_be_mixed():
    """The stamp answers a question the end-to-end mode does not have.

    Three subdirectories can be of three vintages; one directory written by one invocation
    cannot. So the enforcement lives where the hazard is, and its absence here is the design
    rather than an omission.
    """
    assert set(_env("smfret-smoke-env.tsv")) & {"round", "port_sha256"} == set()
    assert _env("smfret-smoke-env.tsv")["mode"] == "end-to-end"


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
    found = [r for r in rows if (r.tier, r.subject) == (tier, subject)]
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
    assert not [r for r in rows if r.verdict == "pass"]
    assert sum(r.verdict == "fail" for r in rows) == 3
    assert all(r.subject == "files" for r in rows if r.verdict == "fail")
    for r in rows:
        if r.subject == "files":
            assert r.actual.startswith("0 files (missing "), r
    # The tier order is `compare`'s and not the committed table's, so assert it here too:
    # a table that was written in the right order by luck is not the same fact.
    order = {"structural": 0, "bytes": 1, "fit": 2}
    seen = [(r.stage, order[r.tier]) for r in rows]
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
    assert _one(rows, "structural", "_spotf_spots.csv").verdict == "fail"
    assert "x198" in _one(rows, "structural", "_spotf_spots.csv").actual
    cross = _one(rows, "structural", "_spotf_spots.csv vs .traces")
    assert cross.verdict == "fail" and cross.actual == "198 == 199"
    # And the reverse: the reference's count in the CSV, a short `.traces`, still caught.
    _write_spots(tmp_path / "hel1_spotf_spots.csv", 199)
    _write_traces(tmp_path / "hel1.traces", molecules=198)
    again = _rows(tmp_path)
    assert _one(again, "structural", ".traces").verdict == "fail"
    reverse = _one(again, "structural", "_spotf_spots.csv vs .traces")
    assert (reverse.verdict, reverse.actual) == ("fail", "199 == 198"), (
        "the row compares the port's two files to each other; a check that compared either "
        "of them to the reference's 199 would call this pass")
    assert _one(again, "structural", ".traces body").verdict == "pass", (
        "a self-consistent 198 passes its own arithmetic — which is why the reference "
        "comparison is a separate row from the file's internal one")


def test_bytes_are_judged_even_where_the_structure_is_right(tmp_path):
    """A `.traces` with the reference's exact header and 23 880 bytes of zeroes.

    Every structural row about it passes. The digest is what catches it, which is the other
    half of the two-tier argument: neither tier subsumes the other.
    """
    _write_traces(tmp_path / "hel1.traces")
    rows = _rows(tmp_path)
    assert _one(rows, "structural", ".traces").verdict == "pass"
    assert _one(rows, "structural", ".traces body").verdict == "pass"
    digest = _one(rows, "bytes", ".traces")
    assert digest.verdict == "fail" and digest.actual != digest.expected


def test_a_shifted_fit_fails_the_spot_bar_while_its_structure_stays_clean(tmp_path):
    """One pixel of translation, which no structural check can see and no digest is taken of.

    The target landmarks are derivable from the dimensions, so they are untouched and the
    structural row passes — exactly the case #120 built the third tier for.
    """
    mapping = _reference_mapping()
    mapping["source points"] = [[x + 1.0, y] for x, y in mapping["source points"]]
    (tmp_path / "hel1_mapping.json").write_text(json.dumps(mapping), encoding="utf-8")
    rows = _rows(tmp_path)
    assert _one(rows, "structural", "_mapping.json").verdict == "pass"
    fit = _one(rows, "fit", "_mapping.json")
    assert fit.verdict == "fail"
    assert int(fit.actual.split()[0]) < sr.FIT_BAR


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
    assert fit.actual == f"{sr.FIT_BAR} of 199", "the specimen must sit exactly on the bar"
    assert fit.verdict == "pass"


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
    assert row.verdict == "fail"
    assert row.expected.startswith("512x512")
    assert row.actual.startswith("256x256")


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
    assert row.verdict == "pass", row
    assert row.expected == {r["suffix"]: r["canonical_sha256"]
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
    assert row.verdict == "fail"
    assert "path survived canonicalising" in row.actual


# =============================================================================================
# Agreement with a prediction, which is what #127's definition of done was restated as
# =============================================================================================

def test_a_prediction_of_pass_is_agreement_with_pass_and_nothing_else():
    """The half that was already there, kept explicit so the other half is visibly the change."""
    assert sr.agrees("pass", "pass")
    assert not sr.agrees("fail", "pass")
    assert not sr.agrees("missing", "pass")


@pytest.mark.parametrize("predicted", ["not-comparable", "reference-noise"])
def test_a_licensed_red_is_a_fail_and_not_a_missing_file(predicted):
    """`predicted` names a discriminator, so agreement is not string equality.

    Two directions matter and a third must not be allowed. A predicted-red row going **green**
    fails, which is the half that earns its keep — a green `.h5` row means somebody's run
    directory happened to be the same length as #79's and the digest is not the evidence it
    looks like. And `missing` is a file that was never written, which no prediction here
    licenses: a port that stopped writing the `.h5` would otherwise satisfy the prediction that
    its digest is unreachable.
    """
    assert sr.agrees("fail", predicted)
    assert not sr.agrees("pass", predicted)
    assert not sr.agrees("missing", predicted)


def test_exactly_three_rows_are_predicted_to_say_something_other_than_pass():
    """The count is a ratchet: down when a ticket closes one, up only with a measurement.

    Asserted on the predictions themselves rather than on the committed table, so closing one
    of them is a code change under review — the shape the silent-row count and ADR 0015's
    `Reference: NONE` already use.

    **Three, and #138 specified two.** The QC image is the third, and the both-ways assertion is
    what found it: the prediction was written from a reading of `the-bar.md` §2's *"the QC image
    gets no bar of its own"* that took **no tolerance** to mean **no license**. #125 measured
    that row red and coined its discriminator in the same subsection.
    """
    licensed = {key: p.verdict for key, p in sr.PER_STAGE.predictions.items()
                if p.verdict != "pass"}
    assert licensed == {
        (1, "bytes", "_mapping_qc_image.tif"): "display-rescale",
        (3, "bytes", ".h5"): "not-comparable",
        (3, "bytes", "_fret_source_bg.tif"): "reference-noise",
    }


def test_each_licensed_red_cites_the_ticket_that_measured_it():
    """A prediction's bar is a measurement and a citation, so the citation is not optional.

    The three are licensed by **different** things — the QC image by whether `display_max`
    survived the re-fit, the `.h5` by the row's own identity, the background plane by *which*
    voxels differ. That is why there is no taxonomy of reds to write: each name is one
    measurement, and a bare `fail` would have thrown two of the three analyses away.
    """
    for key, ticket in (((1, "bytes", "_mapping_qc_image.tif"), "125"),
                        ((3, "bytes", ".h5"), "137"),
                        ((3, "bytes", "_fret_source_bg.tif"), "135")):
        why = sr.PER_STAGE.predictions[key].why
        assert f"#{ticket}" in why, key
        assert "the-bar.md" in why, key


def test_the_two_rounds_share_two_licenses_and_disagree_about_ten_rows():
    """One artifact cannot be both the bar and the witness, and the predictions are why.

    The `.h5`'s digest is unreachable and the QC image's display range is rescaled in **either**
    round — the first is a property of the format and the second of stage 1 having no fit to
    plant. Everything else downstream of the fit is red end to end and green per stage, which is
    the whole reason #139 split the table in two.
    """
    per_stage = sr.PER_STAGE.predictions
    smoke = sr.END_TO_END.predictions
    for key in ((3, "bytes", ".h5"), (1, "bytes", "_mapping_qc_image.tif")):
        assert per_stage[key] == smoke[key], key
    red = {key for key, p in smoke.items() if p.verdict != "pass"}
    assert len(red) == 12
    assert sum(key[1] == "bytes" for key in red) == 10, (
        "byte-equality end to end is available for 4 of the 14 digested outputs")
    assert {key for key, p in per_stage.items() if p.verdict != "pass"} <= red


def test_the_finding_json_is_the_fourth_fit_independent_output_and_1_said_three():
    """Measured at #138, and the reason is what makes it worth a row rather than a footnote.

    §1 counted three — stage 1's averaged planes, computed *before* the fit. The finding JSON
    records the eight thresholds, the slice bounds and five paths and **nothing the stage
    found**, so its canonical digest cannot move with the fit. Which is the same property that
    let #132 corroborate that digest from a different run directory, and it makes this the one
    byte-exact row of an end-to-end run saying the parameters crossed the seam intact.
    """
    record = json.loads((REF / "hel1_spotf_finding.canonical.json").read_text(encoding="utf-8"))
    assert "_spotf_finding.json" in sr._FIT_INDEPENDENT
    assert (2, "bytes", "_spotf_finding.json") not in sr.END_TO_END.predictions
    assert not {key for key in record if "spot" in key and "count" in key}, (
        "the finding JSON records something the stage found, so its digest can move")
    assert len(sr._FIT_INDEPENDENT) == 4


# =============================================================================================
# `--per-stage`: one root, three subdirectories, and the merge that is of verdicts
# =============================================================================================

def _stamped(root, round_id="r1", digest="d1", stages=(1, 2, 3)):
    for stage in stages:
        directory = sr.stage_dir(root, stage)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / sr.STAMP).write_text(
            f"key\tvalue\nround\t{round_id}\nport_sha256\t{digest}\n", encoding="utf-8")
    return root


def test_each_row_is_read_from_the_subdirectory_of_the_stage_that_wrote_it(tmp_path):
    """The load-bearing property of the mode, and the hazard it has to avoid.

    Stage 3's directory holds a **planted** `hel1_spotf_spots.csv` — the reference's own copy,
    because the finding JSON names it and the plugin opens it. So a comparator that looked for
    each output wherever it could find it would score `_spotf_spots.csv` against a file the
    port never wrote, and `_spotf_spots.csv vs .traces` — the one row that judges the port
    against *itself* — would compare the reference's count with the port's.

    Here the port wrote 198 spots and the planted reference copy has 199. Both structural rows
    must read 198.
    """
    _stamped(tmp_path)
    _write_spots(sr.stage_dir(tmp_path, 2) / "hel1_spotf_spots.csv", 198)
    _write_spots(sr.stage_dir(tmp_path, 3) / "hel1_spotf_spots.csv", 199)
    _write_traces(sr.stage_dir(tmp_path, 3) / "hel1.traces", molecules=198)

    rows = sr.compare(tmp_path, out=io.StringIO(), per_stage=True)

    spots = _one(rows, "structural", "_spotf_spots.csv")
    assert spots.verdict == "fail" and "x198" in spots.actual
    cross = _one(rows, "structural", "_spotf_spots.csv vs .traces")
    assert (cross.verdict, cross.actual) == ("pass", "198 == 198"), (
        "the cross-file row read stage 3's planted copy rather than stage 2's own output")


def test_the_files_row_of_each_stage_counts_only_its_own_subdirectory(tmp_path):
    """A stage's output list is per stage, so putting stage 2's outputs in stage 1 changes both."""
    _stamped(tmp_path)
    for suffix in ("_mapping_average_image.tif", "_mapping_average_target.tif"):
        (sr.stage_dir(tmp_path, 1) / f"hel1{suffix}").write_bytes(b"x")
    rows = sr.compare(tmp_path, out=io.StringIO(), per_stage=True)
    counts = {r.stage: r.actual for r in rows if r.subject == "files"}
    assert counts[1].startswith("2 files (missing ")
    assert counts[2].startswith("0 files (missing ") and counts[3].startswith("0 files (missing ")


def test_an_unportable_output_is_canonicalised_against_its_own_subdirectory(tmp_path):
    """Nothing is ever copied, and this is the row that would break if anything were.

    `_spotf_finding.json` records the directory it was written into. Under `--per-stage` that
    directory is `stage2`, not the root — so the digest only lands on the manifest's
    `canonical_sha256` if each row is canonicalised against the subdirectory that wrote it.
    Canonicalising against the root leaves `stage2\\` behind in the bytes.
    """
    _stamped(tmp_path)
    where = sr.stage_dir(tmp_path, 2)
    canonical = (REF / "hel1_spotf_finding.canonical.json").read_text(encoding="utf-8")
    (where / "hel1_spotf_finding.json").write_text(
        canonical.replace("<run>", str(where).replace("\\", "\\\\")), encoding="utf-8")

    row = _one(sr.compare(tmp_path, out=io.StringIO(), per_stage=True),
               "bytes", "_spotf_finding.json")

    assert row.verdict == "pass", row


def test_a_root_whose_three_stages_disagree_about_the_round_is_refused(tmp_path):
    """#139 part 4: three subdirectories of different vintage would merge into one green table.

    Recording the vintage without enforcing it was declined on #124's evidence — the
    stale-reference habit was caught 2 of 9 by luck, so a mismatch visible only to someone who
    opens a file is not a defence.
    """
    _stamped(tmp_path, stages=(1, 2))
    _stamped(tmp_path, round_id="r2", stages=(3,))
    with pytest.raises(ValueError, match="one round"):
        sr.round_stamp(tmp_path)


def test_a_stage_re_run_on_its_own_leaves_no_stamp_and_is_refused(tmp_path):
    """`--stage N --out <root>/stageN` is how a stage gets re-run, and it writes no stamp.

    So the absence is the signal, and it has to be refused rather than defaulted — a root
    missing one stamp is exactly the mixed-vintage case, seen from the other side.
    """
    _stamped(tmp_path, stages=(1, 3))
    sr.stage_dir(tmp_path, 2).mkdir(parents=True, exist_ok=True)
    with pytest.raises(ValueError, match="stage2"):
        sr.round_stamp(tmp_path)


def test_three_agreeing_stages_are_one_round_and_it_is_reported(tmp_path):
    """The converse, so the two refusals above are checks rather than constants."""
    _stamped(tmp_path, round_id="20260810T000000Z-abcd1234", digest="c0ffee")
    assert sr.round_stamp(tmp_path) == {"round": "20260810T000000Z-abcd1234",
                                        "port_sha256": "c0ffee"}


def test_comparing_per_stage_reads_the_stamp_before_it_reads_an_output(tmp_path):
    """The refusal cannot be somewhere a caller might skip, so it is inside `compare`.

    A table is the thing that must never be written from a mixed round, and `write_table` is
    not the only door to one — `compare` is.
    """
    sr.stage_dir(tmp_path, 1).mkdir(parents=True)
    with pytest.raises(ValueError):
        sr.compare(tmp_path, out=io.StringIO(), per_stage=True)


def test_the_two_halves_of_the_round_spell_the_stamp_the_same_way():
    """The contract the two files cannot share a module for, checked across the seam.

    `smfret_reference.py` takes no third-party import and `smfret_port_run.py` imports
    `pyfiji`, so neither may import the other and the stamp's name, layout and keys are
    spelled twice. This is what keeps the two spellings one fact: the driver writes a stamp,
    the comparator's own reader accepts it, and both agree where a stage's directory is.
    """
    sys.path.insert(0, str(ROOT / "tools"))
    import smfret_port_run as pr

    assert pr.STAMP == sr.STAMP
    root = pathlib.Path(__file__).parent            # any directory; nothing is written here
    assert pr.stage_dir(root, 2) == sr.stage_dir(root, 2)


def test_a_stamp_the_driver_wrote_is_one_the_comparator_accepts(tmp_path):
    """The round trip, rather than two lists of keys that happen to match today."""
    sys.path.insert(0, str(ROOT / "tools"))
    import smfret_port_run as pr

    digest = pr.port_digest(ROOT / "docs" / "wayfinder" / "smfret-reference")
    round_id = pr.new_round_id()
    for stage in (1, 2, 3):
        pr.write_stamp(pr.stage_dir(tmp_path, stage), round_id, digest)

    assert sr.round_stamp(tmp_path) == {"round": round_id, "port_sha256": digest}


def test_nothing_in_the_committed_verdict_names_a_machine():
    """A verdict is built from somebody's run directory, so it gets the sweep's rule too."""
    for name in ("smfret-verdict.tsv", "smfret-verdict-env.tsv",
                 "smfret-smoke.tsv", "smfret-smoke-env.tsv"):
        text = WAY.joinpath(name).read_text(encoding="utf-8")
        assert not re.search(r"[A-Za-z]:\\|/Users/|AppData", text), name
