"""Turn a completed smFRETanalyzer reference run into the committed reference, and judge a port against it.

    python tools/smfret_reference.py --run     <a reference run directory>          # #79
    python tools/smfret_reference.py --compare <a --per-stage root> --per-stage    # the bar
    python tools/smfret_reference.py --compare <an end-to-end run> --end-to-end    # the witness

[#79](https://github.com/aseeber/PyFiji/issues/79) is the ticket: the Java plugin's own
output on the author's own test file, as the reference
[map #77](https://github.com/aseeber/PyFiji/issues/77)'s port is asserted against. The run
itself is `tools/smfret_reference.js`, driven inside the team's Fiji; this packages what it
produced, and the two halves are separate on purpose — a launch is expensive and this is
re-runnable against a run directory that already exists.

`--compare` is the other end of the same fact:
[#126](https://github.com/aseeber/PyFiji/issues/126) building
[#120](https://github.com/aseeber/PyFiji/issues/120)'s bar. It reads a directory of somebody
else's outputs and writes `docs/wayfinder/smfret-verdict.tsv`. It **imports nothing of the
port** — [ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s #98 addendum §1 forbids
that, and a comparison over a directory is the same fact as the bar being over outputs.

WHAT MAY BE COMMITTED, AND THE ANSWER IS NOT "THE OUTPUTS"
=========================================================
15 files come out and **2 of them embed absolute paths**, measured rather than assumed:
`_spotf_finding.json` carries five (`root name`, `image name`, `mapping file`, `masks file`,
`spots file`) and the `.h5` carries them too — measured at
[#120](https://github.com/aseeber/PyFiji/issues/120) down to which fields: the `.h5`'s are
`spot-json-file` and `spot-json-file-contents`, the latter being the finding JSON's verbatim
text, which is why **one** rule covers both files. Three consequences:

* **Neither may be committed raw** — they name a teammate's home directory, which is what
  `tools/redaction_sweep.py` exists to forbid.
* **Their raw digests are not portable.** Re-run in a different directory and those two
  bytes change while nothing about the plugin has. So the manifest carries a `portable`
  column, and a comparison that treats all 15 alike would fail on two rows for a reason
  that is about the filesystem. The other 13 are path-free and their digests travel.
* **So every row carries a second digest.** #120 made the bar the port clears **bytes**,
  which left these two with nothing to be compared against. `canonical_sha256` is the
  digest after `_canonicalise`, and on a path-free file that function is the identity — so
  the 13 portable rows have the two columns equal, which is the invariant
  `tests/test_smfret_reference.py` asserts rather than trusting the column.

**And on one of the two the second digest turned out not to be a bar.**
[#137](https://github.com/aseeber/PyFiji/issues/137) measured it: the substitution is
length-changing, and an `.h5` records its own object sizes and offsets, so identical data
written under run directories of different lengths canonicalises to different digests.
`_NOT_COMPARABLE` names the row and the reason; `docs/wayfinder/hdf5-writer.tsv` has the
specimens. The finding JSON is unaffected — it is text and describes none of its own
lengths — which is the distinction the one-rule claim was hiding.

WHAT IS WORTH MOST HERE
=======================
`_mapping.json` is 253 bytes, holds no path, and is **TurboReg's affine fit** — the one
call site [#83](https://github.com/aseeber/PyFiji/issues/83) identified as computing a
number no ij1 row could have, and therefore [#84](https://github.com/aseeber/PyFiji/issues/84)'s
whole subject. Its `target points` are derivable from the image dimensions alone; its
`source points` are the only numbers in the entire reference that no reading of ij1 could
predict.

WHAT `--compare` JUDGES, AND THE ONE FILE IT CANNOT JUDGE BY DIGEST
===================================================================
Two tiers per stage, structural before bytes — [#120](https://github.com/aseeber/PyFiji/issues/120)
§4. Structural earns its place on the **failure** path and not the success path: a port
producing 198 molecules fails two opaque digests on a 23 KB and a 65 KB file and neither says
the word `198`. It also checks the port's outputs **against each other**, because 199 is
recorded twice in two files neither of which knows the other, and that check still works on
data the reference has never seen.

`_mapping.json` is the one output with no bytes to compare, because everything downstream of
the fit depends on the fit and a fit is a flat optimum (`docs/wayfinder/affine-fit.md` §4). Its
bar is a third tier: recover each map from its own three landmark correspondences, push the
committed reference's 199 spots through both, and require **at least 188 on the same `(int)`**.
That is measured rather than chosen, it is stated in the unit a byte is in because the px
reading orders the candidates backwards, and it is bound to this one specimen.

TWO ROUNDS, TWO COMMITTED TABLES, AND THE MODE IS NEVER INFERRED
===============================================================
[#139](https://github.com/aseeber/PyFiji/issues/139) split the artifact in two and
[#138](https://github.com/aseeber/PyFiji/issues/138) built both. `--per-stage` is **the bar**:
one root of `stage1|stage2|stage3`, each row read from and canonicalised against the
subdirectory that wrote it, verdict in `smfret-verdict.tsv`. `--end-to-end` is **the witness**:
one directory where each stage read what the last one wrote, verdict in `smfret-smoke.tsv`. One
artifact cannot be both — a 23-row table assembled from three per-stage runs claims the port
reproduces the reference while the pipeline was never run whole.

**One of the two flags is required**, because a directory of outputs does not say which round
produced it — the same fact that makes `--label` the operator's. #128 established that this tool
must never read its mode off the contents it finds, so it is not allowed to guess here either.

EVERY ROW CARRIES A PREDICTION, AND THE TABLE CAN ONLY SAY WHAT IT SAYS
======================================================================
A port run directory and `hel1.tif` are both absent from a checkout, so this bar can never be
green by default and a **committed table** is what the suite carries — `menutree` and
`tools/qt_origins.py`'s idiom. That is
[ADR 0015](../docs/adr/0015-evidence-for-another-implementation.md)'s thirty-first caution:
`tests/test_smfret_verdict.py` can confirm the table says what it says and nothing more.
The corroboration is re-running this arm, which unlike a reference re-take is pure Python over
a directory rather than a Fiji launch — and each env file records **when** it was produced, so
an unfalsifiable table at least carries its own age.

What the test asserts is **not** that every row passed. Three rows of the bar and twelve of the
witness cannot, for measured reasons, so `#127`'s criterion is *agreement between the verdict and
a prediction committed before the round was run* — `agrees` is the rule, `_PER_STAGE_PREDICTIONS`
and `_END_TO_END_PREDICTIONS` are the predictions, and `the-bar.md` §5 is the reasoning.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import struct
import sys
from typing import NamedTuple

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "wayfinder" / "smfret-reference"
WAY = ROOT / "docs" / "wayfinder"
VERDICT = WAY / "smfret-verdict.tsv"
VERDICT_ENV = WAY / "smfret-verdict-env.tsv"
SMOKE = WAY / "smfret-smoke.tsv"
SMOKE_ENV = WAY / "smfret-smoke-env.tsv"

#: The bar on the affine fit: how many of the reference's 199 spots the port's map must put
#: on the same `(int)` as TurboReg's. #120 §2 measured 11 crossings for the two best
#: candidates and 9 for the third, so 188 is the floor all three clear and
#: `skimage.AffineTransform.estimate` fails at 0. Measured, discriminating, and bound to this
#: one specimen — a second microscope's channel map needs it re-measured.
FIT_BAR = 188

#: The 15 outputs, per stage, with why each is kept. ADR-adjacent: seven exist **only**
#: because `diagnostic_mode = true` is hard-coded in all three classes, and they are kept
#: because they are free intermediate references — half the port's stages can be checked
#: against them rather than only against the end of the pipeline.
MANIFEST: list[tuple[int, str, str]] = [
    (1, "_mapping.json", "documented output — TurboReg's affine fit"),
    (1, "_mapping_qc_image.tif", "documented output"),
    (1, "_mapping_average_image.tif", "diagnostic_mode"),
    (1, "_mapping_average_target.tif", "diagnostic_mode"),
    (1, "_mapping_average_source.tif", "diagnostic_mode"),
    (2, "_spotf_finding.json", "documented output"),
    (2, "_spotf_qc_image.tif", "documented output"),
    (2, "_spotf_masks.tif", "documented output"),
    (2, "_spotf_spots.csv", "the stage 2 -> stage 3 contract"),
    (2, "_spotf_fg_smooth.tif", "diagnostic_mode"),
    (2, "_spotf_bg_smooth.tif", "diagnostic_mode"),
    (3, ".h5", "documented output"),
    (3, ".traces", "documented output"),
    (3, "_fret_target_bg.tif", "diagnostic_mode"),
    (3, "_fret_source_bg.tif", "diagnostic_mode"),
]

#: What makes a file's bytes machine-specific. Deliberately wider than the leak itself —
#: `redaction_sweep` owns the leak; this owns *portability*, and a digest that moves with
#: the run directory is not portable even where the path names nobody.
_PATHISH = re.compile(rb"[A-Za-z]:\\|/Users/|AppData", re.I)

#: The one output whose `canonical_sha256` is **not a bar**, and the sentence that says why in
#: the cell where a bare digest would otherwise be.
#:
#: [#137](https://github.com/aseeber/PyFiji/issues/137) measured what
#: [#120](https://github.com/aseeber/PyFiji/issues/120) assumed. `_canonicalise` is
#: length-changing — `<run>` is shorter than the path it replaces — and an `.h5` records its own
#: object sizes and offsets, so the substitution fixes the *text* of the path and leaves the
#: lengths of the original behind. `docs/wayfinder/hdf5-writer.tsv`'s `canonical` group has the
#: two specimens: same-length run directories agree, one character longer disagrees. #79's run
#: directory is redacted, so nothing can aim at this row.
#:
#: The row is kept and still reports `fail`, because a row that vanished would be a row nobody
#: reads. What it stops doing is presenting a digest as though matching it were possible.
#: `the-bar.md` §3 carries the finding and the replacement bar, which is the port's own suite
#: opening the file and asserting its seven datasets.
#:
#: **This dictionary is where the `predicted` column will come from**, which is
#: [#138](https://github.com/aseeber/PyFiji/issues/138)'s and not built here. `the-bar.md` §5
#: restates #127's definition of done as *every row's verdict equals its committed prediction*,
#: because two rows cannot say `pass` and a criterion stated as a value cannot express that.
#: The second is `3 / bytes / _fret_source_bg.tif`, whose license is a different one —
#: [#135](https://github.com/aseeber/PyFiji/issues/135)'s boundary sites rather than a format
#: that records its own lengths — so a prediction names its discriminator and the keys grow past
#: the suffix this one is keyed by.
_NOT_COMPARABLE = {
    ".h5": "not comparable: canonicalising is length-changing and an .h5 records its own "
           "offsets, so this digest is only comparable between runs whose directory paths "
           "are the same length — hdf5-writer.tsv's `canonical` group, the-bar.md §3",
}


# =============================================================================================
# The two rounds, and the predictions each one commits to before it is run
# =============================================================================================

class Prediction(NamedTuple):
    """What a row is predicted to say, and the citation that licenses the prediction.

    `verdict` is `pass`, or **the name of the discriminator** that licenses a red — never a
    severity. `the-bar.md` §5: the two licensed reds in the per-stage round are not the same
    kind, and a bare `fail` would have been the whole story for one and thrown the other's
    analysis away. So the name says which measurement to go and read.

    The bar for a third prediction is the one these paid: a measurement and a citation, not a
    judgement that a row looks close enough.
    """

    verdict: str
    why: str


#: What every row not named below is predicted to say.
_PASS = Prediction("pass", "")

#: The `.h5`'s, which is the one prediction both rounds share — its digest is unreachable for a
#: reason that has nothing to do with what read what, and would outlive a perfect fit.
_NOT_COMPARABLE_H5 = Prediction(
    "not-comparable",
    "#137 measured that canonicalising is length-changing and an .h5 records its own offsets, so "
    "no writer reaches the committed digest and #79's directory length is redacted. The row's "
    "own identity licenses it and nothing finer exists to check — the-bar.md §3, "
    "hdf5-writer.tsv's `canonical` group")

#: The QC image's, and the answer to the question [#125](https://github.com/aseeber/PyFiji/issues/125)
#: parked *here* — *"making the comparator say which [kind of red] is #138's `--per-stage`
#: vocabulary"*. Shared by both rounds too, because stage 1's per-stage unit plants nothing:
#: `NEEDS[1]` is empty, so stage 1 computes its own fit in either mode and #131 measured all five
#: of its outputs byte-identical between the two directories.
_DISPLAY_RESCALE = Prediction(
    "display-rescale",
    "#125's two kinds of red, and this is the second: `display_max` is 52 under TurboReg's map "
    "and 51 under the port's, and the 8-bit cast scales by 256/(max-min+1) off that extreme, so "
    "a 16-bit plane differing on 6% of its area becomes an 8-bit channel differing on 98.8%. "
    "Handed TurboReg's own affine the port reproduces the file byte for byte (#131), so the fit "
    "is the only free variable — the-bar.md §2, affine-fit-python.tsv's `qc` group")

#: **The per-stage round's three licensed reds**, keyed by the row's whole identity rather than by
#: a suffix, because two of the three are about one row and not about a format.
#:
#: This is what [#138](https://github.com/aseeber/PyFiji/issues/138) said would be
#: `_NOT_COMPARABLE` grown a `predicted` value, and building it separated two things that ticket
#: had as one. `_NOT_COMPARABLE` above is a sentence that replaces a **digest**, true in both
#: rounds; a prediction is about a row **in a round**. The `.h5` needs both; the other two need
#: only a prediction, since their digests are perfectly reachable and simply differ. One
#: dictionary would have had to be two things.
#:
#: **Three, and #138 said two.** The third is `1 / bytes / _mapping_qc_image.tif`, and the
#: both-ways assertion is what found it on the first round it was pointed at — predicted `pass`,
#: observed `fail`, which is the direction that reads as a bug in the port until you look. #125
#: and #131 had both measured this row red and had both left naming it to this ticket, so the
#: prediction was written from a reading of *"the QC image gets no bar of its own"* that confused
#: **no tolerance** with **no license**. The row needs no third tier; it needs a name, and #125
#: had already coined it.
_PER_STAGE_PREDICTIONS: dict[tuple[int, str, str], Prediction] = {
    (1, "bytes", "_mapping_qc_image.tif"): _DISPLAY_RESCALE,
    (3, "bytes", ".h5"): _NOT_COMPARABLE_H5,
    (3, "bytes", "_fret_source_bg.tif"): Prediction(
        "reference-noise",
        "#135 measured one differing 16-bit voxel of 3 932 160, at one of the twelve boundary "
        "sites the substituted spline's last ULP can reach — computed from the specimen and the "
        "committed affine alone. **Which** voxels differ is the discriminator, so a wrong "
        "algorithm cannot satisfy it — the-bar.md §3, affine-fit-python.tsv's `warp` group"),
}

#: One cause with one measurement behind it, over every row that is red end to end for no reason
#: of its own: the port's fit clears the 188-spot bar and still crosses 11 of 199 spots, so every
#: byte sampled through it differs. One name rather than nine, because a second name would have
#: to be a second measurement.
_FIT_DIVERGENCE = Prediction(
    "fit-divergence",
    "downstream of the affine, which is a flat optimum: the port's fit clears the 188-spot bar "
    "and still puts 11 of the reference's 199 spots on a different source pixel, so every byte "
    "sampled through it differs — the-bar.md §1 and §2, affine-fit.md §4")

#: The four digested outputs whose bytes do **not** depend on the fit, and therefore the only
#: `bytes` rows that can be green in an end-to-end run. §1 said three — stage 1's averaged
#: planes, computed *before* the fit — and the fourth is the one this ticket measured:
#: `_spotf_finding.json` records the eight thresholds, the slice bounds and five paths, and
#: **nothing the stage found**. So its canonical digest is fit-independent by construction, which
#: is also why [#132](https://github.com/aseeber/PyFiji/issues/132) could corroborate that digest
#: from a different run directory at all (§6).
#:
#: It earns its keep here rather than being a curiosity: it is the one **byte-exact** row of an
#: end-to-end run that says the parameters crossed the stage-1-to-stage-2 seam intact, which is
#: precisely the failure §1 says the per-stage unit cannot catch.
_FIT_INDEPENDENT = ("_mapping_average_image.tif", "_mapping_average_target.tif",
                    "_mapping_average_source.tif", "_spotf_finding.json")

#: **The end-to-end round's twelve.** Ten `bytes` rows are red here that are green per stage,
#: which is exactly why #139 refused to let one artifact be both the bar and the witness — and
#: the two rows the `.h5` and the QC image carry their own licenses into.
#:
#: **Two of the twelve are structural**, which is the finding
#: [#133](https://github.com/aseeber/PyFiji/issues/133) recorded in §6: run on its own fit the
#: port writes **198** spots rather than 199, so a fit inside §2's tolerance changes how many
#: maxima survive `smFRETSpotFinder`'s four thresholds. The `.traces` header inherits the count.
#: The two structural rows that stay green are the ones that judge the port against **itself** —
#: `.traces body`'s own arithmetic and `_spotf_spots.csv vs .traces` — and them staying green on
#: 198 is the whole argument for having them: they need no reference at all, only a pipeline that
#: carried the count.
_END_TO_END_PREDICTIONS: dict[tuple[int, str, str], Prediction] = {
    (1, "bytes", "_mapping_qc_image.tif"): _DISPLAY_RESCALE,
    (3, "bytes", ".h5"): _NOT_COMPARABLE_H5,
    (2, "structural", "_spotf_spots.csv"): _FIT_DIVERGENCE,
    (3, "structural", ".traces"): _FIT_DIVERGENCE,
}
_END_TO_END_PREDICTIONS.update({
    (stage, "bytes", suffix): _FIT_DIVERGENCE
    for stage, suffix, _why in MANIFEST
    if suffix not in ("_mapping.json", ".h5", "_mapping_qc_image.tif") + _FIT_INDEPENDENT
})


class Round(NamedTuple):
    """One of the two ways a port is judged, and the one committed home its verdict has.

    #139 part 1: the per-stage round is the **bar** — 13 of 15 outputs byte-reachable, because
    each stage reads what the Java plugin actually read — and the end-to-end round is the
    **witness**, the only one that can catch an error living in the seam between two stages. One
    artifact cannot be both: a 23-row green table assembled from three per-stage runs claims the
    port reproduces the reference while the pipeline was never run whole.

    So the round decides the layout, the predictions and the file, and **the flag's presence is
    the mode** — never the directory's contents. #128 established that `--compare` must not read
    its mode off what it finds, which is the same property that lets it judge a port it may not
    import.
    """

    flag: str
    per_stage: bool
    table: pathlib.Path
    env: pathlib.Path
    predictions: dict[tuple[int, str, str], Prediction]


PER_STAGE = Round("--per-stage", True, VERDICT, VERDICT_ENV, _PER_STAGE_PREDICTIONS)
END_TO_END = Round("--end-to-end", False, SMOKE, SMOKE_ENV, _END_TO_END_PREDICTIONS)
ROUNDS = {"per-stage": PER_STAGE, "end-to-end": END_TO_END}


def agrees(verdict: str, predicted: str) -> bool:
    """Whether a row's observed verdict is the one its committed prediction said it would be.

    **Not string equality**, because `predicted` names a discriminator rather than a verdict.
    Three cases and each is a decision:

    * A predicted `pass` agrees only with `pass`.
    * A licensed red agrees only with `fail`. A predicted-red row going **green** fails, which
      is the half that earns its keep — a green `.h5` row means somebody's run directory
      happened to be the same length as #79's, and the digest is not the evidence it looks like.
    * `missing` agrees with nothing. A file that was never written is not a licensed red, so a
      port that stopped writing the `.h5` cannot satisfy the prediction that its digest is
      unreachable.
    """
    return verdict == "pass" if predicted == "pass" else verdict == "fail"


# =============================================================================================
# --per-stage's layout, and the one round its three subdirectories have to agree about
# =============================================================================================

#: The stamp `smfret_port_run.py --per-stage` writes into every stage subdirectory. The two
#: halves of the round cannot import each other — this file takes no third-party import and the
#: driver imports `pyfiji` — so the name and its two keys are spelled twice, and
#: `tests/test_smfret_verdict.py` round-trips a stamp the driver wrote through this reader.
STAMP = "round.tsv"


def stage_dir(root, stage: int) -> pathlib.Path:
    """Where stage `stage` of a `--per-stage` round wrote. A formula, for the reason above."""
    return pathlib.Path(root) / f"stage{stage}"


def round_stamp(root) -> dict[str, str]:
    """The one round three stage subdirectories must agree about, or refuse to merge them.

    #139 part 4. Three subdirectories can be produced hours apart from different port code, and
    the merged table would read green for a port that never existed in one piece. Recording the
    vintage in the env file *instead* was declined on [#124](https://github.com/aseeber/PyFiji/issues/124)'s
    evidence: the stale-reference habit was caught 2 of 9 by luck, so a mismatch visible only to
    someone who opens a file is not a defence.

    A **missing** stamp is the same case seen from the other side: `--stage N` into `<root>/stageN`
    is how one stage gets re-run, and it writes no stamp at all. So absence is refused rather
    than defaulted.
    """
    seen = {}
    for stage in (1, 2, 3):
        path = stage_dir(root, stage) / STAMP
        if not path.is_file():
            raise ValueError(
                f"stage{stage} carries no {STAMP}, so this root is not one --per-stage round. "
                f"A stage re-run on its own with --stage writes no stamp; re-run the round")
        seen[stage] = tuple(sorted(
            (r["key"], r["value"]) for r in _tsv(path)))
    if len(set(seen.values())) != 1:
        raise ValueError(
            "the three stages are not from one round, so their verdicts do not describe one "
            "port: " + "; ".join(f"stage{s}={dict(v).get('round')}" for s, v in seen.items()))
    return dict(next(iter(seen.values())))


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _forms(run: pathlib.Path) -> list[str]:
    """Every spelling of the run directory a plugin output has been seen to carry.

    Longest first, so the JSON-escaped form is consumed before the plain one it contains.
    `str.replace` rather than a regex, for `tools/zproject_reference.js`'s reason: a
    directory holding a regex metacharacter must not silently fail to redact.
    """
    forms = [str(run), str(run).replace("\\", "/"), str(run).replace("\\", "\\\\")]
    return sorted(forms, key=len, reverse=True)


def _redact(text: str, run: pathlib.Path) -> str:
    """Replace the run directory with `<run>`, both slash spellings and JSON-escaped."""
    for form in _forms(run):
        text = text.replace(form, "<run>")
    return text


def _canonicalise(data: bytes, run: pathlib.Path) -> bytes:
    """`_redact` at the byte level, which is what makes an unportable digest portable.

    [#120](https://github.com/aseeber/PyFiji/issues/120)'s answer to the two outputs whose
    bytes move with the run directory. The rule is deliberately the *whole* rule — replace
    the run directory, touch nothing else — so it can be restated in one sentence and
    recomputed by anything that can read a file, with no HDF5 reader and no JSON parser.

    The result is a digest input and **not a valid file of its own format**: the token is
    shorter than the path it replaces, so an `.h5`'s internal offsets no longer describe
    its contents. Nothing is meant to open it.

    Measured on the `.h5` #79 produced: **two** of its seven datasets carry paths,
    `spot-json-file` and `spot-json-file-contents` — the latter being the finding JSON's
    verbatim text, which is why one rule reaches both files. The other five (`spots`,
    `spots-fields`, `background-average-n-frames`, `target-traces`, `source-traces`) are
    path-free.

    **Reaching both files is not the same as making both comparable, and #137 measured the
    difference.** Being length-changing is fatal on a format that records its own object
    sizes: two runs whose directory paths differ by one character produce different canonical
    digests from identical data. On the finding JSON — plain text, no self-description — the
    rule is sound and its digest is a bar. On the `.h5` it is not, and `_NOT_COMPARABLE` is
    where `compare` says so instead of showing a digest.

    On a path-free file this is the identity, so `canonical_sha256 == sha256` for the 13
    portable outputs and a test asserts exactly that rather than trusting the column.
    """
    for form in _forms(run):
        data = data.replace(form.encode("utf-8"), b"<run>")
    return data


def build(run: pathlib.Path, stem: str) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    rows, missing, unportable = [], [], []

    for stage, suffix, why in MANIFEST:
        path = run / f"{stem}{suffix}"
        if not path.exists():
            missing.append(suffix)
            continue
        data = path.read_bytes()
        portable = not _PATHISH.search(data)
        if not portable:
            unportable.append(suffix)
        canonical = _canonicalise(data, run)
        assert not _PATHISH.search(canonical), f"{suffix} is path-bearing after canonicalising"
        rows.append((stage, suffix, len(data), _digest(data),
                     "yes" if portable else "no", _digest(canonical), why))

    if missing:
        print(f"MISSING {len(missing)} of {len(MANIFEST)}: {' '.join(missing)}",
              file=sys.stderr)

    # -- the manifest -------------------------------------------------------------
    lines = ["stage\tsuffix\tbytes\tsha256\tportable\tcanonical_sha256\tkept_because"]
    lines += ["\t".join(str(c) for c in r) for r in rows]
    (OUT / "output-manifest.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # -- the two path-free small outputs, committed raw ---------------------------
    for suffix in ("_mapping.json", "_spotf_spots.csv"):
        src = run / f"{stem}{suffix}"
        if src.exists():
            data = src.read_bytes()
            assert not _PATHISH.search(data), f"{suffix} is path-bearing after all"
            (OUT / f"hel1{suffix}").write_bytes(data)

    # -- the path-bearing JSON, canonicalised, so the artifact IS what the digest is of --
    #
    # This used to be re-dumped `sort_keys=True`, on the reasoning that the raw file's key
    # order is Jackson's and carries no meaning. That is still true about the *meaning* and
    # it stopped being the right artifact at #120: the bar is now bytes, so the order is a
    # byte the port has to reproduce whether or not it means anything, and a sorted copy
    # was the only record of the file and did not preserve it. Writing the canonical form
    # verbatim makes the committed file's own `sha256` equal the manifest's
    # `canonical_sha256`, which a reader can check with any digest tool.
    finding = run / f"{stem}_spotf_finding.json"
    if finding.exists():
        canonical = _canonicalise(finding.read_bytes(), run)
        assert not _PATHISH.search(canonical), "canonicalisation missed a path"
        (OUT / "hel1_spotf_finding.canonical.json").write_bytes(canonical)
        stale = OUT / "hel1_spotf_finding.redacted.json"
        if stale.exists():
            stale.unlink()

    # -- the `.traces` header, parsed rather than described ------------------------
    traces = run / f"{stem}.traces"
    if traces.exists():
        t = traces.read_bytes()
        n_frames = struct.unpack_from("<i", t, 0)[0]
        molecules = struct.unpack_from("<h", t, 4)[0]
        body, expect = len(t) - 6, n_frames * molecules * 2 * 2
        (OUT / "traces-header.tsv").write_text(
            "key\tvalue\n"
            f"n_frames_int32_le\t{n_frames}\n"
            f"molecules_int16_le\t{molecules}\n"
            f"traces\t{molecules * 2}\n"
            f"header_bytes\t6\n"
            f"body_bytes\t{body}\n"
            f"body_expected\t{expect}\n"
            f"layout_agrees\t{str(body == expect).lower()}\n",
            encoding="utf-8")

    print(f"{len(rows)} of {len(MANIFEST)} outputs recorded")
    print(f"portable digests: {len(rows) - len(unportable)}; "
          f"machine-specific: {len(unportable)} ({' '.join(unportable)})")
    return 1 if missing else 0


# =============================================================================================
# --compare: the bar #120 stated, over a directory
# =============================================================================================

class Verdict(NamedTuple):
    """One row of a verdict table: what was judged, what was predicted, and what came out.

    Named rather than a tuple because [#138](https://github.com/aseeber/PyFiji/issues/138) put
    `predicted` **between** `verdict` and `expected` — the readable place for it, and the place
    that moves every positional index after it. A widened row read by number is a row read
    wrong quietly.

    `predicted` is committed and `verdict` is computed; `agrees` is the rule between them.
    `expected` is the reference's own value — the digest or the count the row is judged against —
    which is the word `predicted` could not have, and `CONTEXT.md`'s ninety-first caution.
    """

    stage: int
    tier: str
    subject: str
    verdict: str
    predicted: str
    expected: str
    actual: str
    rule: str


#: The verdict table's columns. `rule` is what was compared and not how it went, so the table
#: stays readable by somebody who has never run the tool — the reason `output-manifest.tsv`
#: carries `kept_because` for the same cost.
VERDICT_COLUMNS = Verdict._fields


def _tsv(path: pathlib.Path) -> list[dict[str, str]]:
    lines = path.read_text(encoding="utf-8").splitlines()
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:] if line]


def _solve3(rows: list[list[float]], rhs: list[float]) -> list[float]:
    """Cramer's rule on a 3x3, which is the whole of the fit recovery.

    Three landmark correspondences determine an affine exactly — six numbers, six degrees of
    freedom — so recovering a candidate's map from what it reported needs no fit library and
    no `numpy`. This module has no third-party import and that is worth keeping: the bar a
    port is judged by should be checkable with a Python nobody had to provision.
    """
    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(rows)
    out = []
    for i in range(3):
        m = [list(r) for r in rows]
        for j in range(3):
            m[j][i] = rhs[j]
        out.append(det(m) / d)
    return out


def affine_from_mapping(mapping: dict) -> tuple[list[float], list[float]]:
    """The target-to-source affine a `_mapping.json` spells, as two rows of three.

    `affine-fit.md` §1: TurboReg is handed three *equal* pairs and returns where it moved the
    source triangle, so the file's `target points` and `source points` are a correspondence
    and `M` maps target to source. The recovery reproduces `affine-fit-python.tsv`'s committed
    `M0`/`M1` to every digit, which is what `tests/test_smfret_verdict.py` asserts.
    """
    target, source = mapping["target points"][:3], mapping["source points"][:3]
    rows = [[float(x), float(y), 1.0] for x, y in target]
    return (_solve3(rows, [float(p[0]) for p in source]),
            _solve3(rows, [float(p[1]) for p in source]))


def spots_on_the_same_int(spots, a, b) -> int:
    """How many spots two maps put on the same sampled pixel.

    `smFRETSpotFinder` samples the smoothed images at `(int)` coordinates, so this is the
    unit a byte is in — and #120 measured that displacement in px has *no* predictive power
    over it while reading as a league table. Python's `int()` truncates toward zero, which is
    Java's `(int)`; every coordinate here is positive, so the two agree anyway.
    """
    agree = 0
    for x, y in spots:
        ax = a[0][0] * x + a[0][1] * y + a[0][2]
        ay = a[1][0] * x + a[1][1] * y + a[1][2]
        bx = b[0][0] * x + b[0][1] * y + b[0][2]
        by = b[1][0] * x + b[1][1] * y + b[1][2]
        agree += (int(ax), int(ay)) == (int(bx), int(by))
    return agree


def reference_spots() -> list[tuple[int, int]]:
    """The committed reference's own 199 spot locations, which are the bar's test points."""
    lines = (OUT / "hel1_spotf_spots.csv").read_text(encoding="utf-8").splitlines()
    return [(int(line.split(",")[0]), int(line.split(",")[1])) for line in lines[1:] if line]


def _spots_shape(path: pathlib.Path) -> tuple[str, int]:
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line]
    return lines[0], len(lines) - 1


def _traces_shape(path: pathlib.Path) -> tuple[int, int, int]:
    data = path.read_bytes()
    frames = struct.unpack_from("<i", data, 0)[0]
    molecules = struct.unpack_from("<h", data, 4)[0]
    return frames, molecules, len(data) - 6


def compare(port: pathlib.Path, stem: str = "hel1", out=sys.stdout,
            per_stage: bool = False, predictions=None) -> list[Verdict]:
    """Judge a directory of outputs against the committed reference, and return the rows.

    Nothing here knows what produced the directory. That is the point: ADR 0020's #98
    addendum §1 forbids the repository importing the port, and reading files is what makes
    this a comparison of *outputs* rather than of code.

    **`per_stage` is #139's layout and it changes where each output is looked for, nothing
    else.** `port` becomes a root of `stage1|stage2|stage3`, and every output is read from —
    and canonicalised against — the subdirectory of the stage that **wrote** it. Both halves of
    that matter. Canonicalising against the root would leave `stage2\\` in
    `_spotf_finding.json`'s bytes, which is the whole reason nothing is copied. And reading each
    output where it was written is what keeps the planted inputs out of the verdict: stage 3's
    directory holds the *reference's* `hel1_spotf_spots.csv`, because its finding JSON names it,
    so a comparator that took the first copy it found would score stage 2's row against a file
    the port never wrote — and `_spotf_spots.csv vs .traces`, the one row that judges the port
    against itself, would compare the reference's count with the port's.

    `predictions` is the round's, and `None` means every row is predicted `pass` — which is what
    a synthetic directory in the suite wants, and why the default is not a round's table.
    """
    port = pathlib.Path(port)
    if per_stage:
        # Before an output is read, not after a table is built: a mixed round must not reach
        # `write_table`, and `compare` is the only door to one that cannot be skipped.
        round_stamp(port)
    where = {stage: stage_dir(port, stage) if per_stage else port for stage in (1, 2, 3)}
    predictions = {} if predictions is None else predictions
    wrote = {suffix: stage for stage, suffix, _why in MANIFEST}

    def found(suffix: str) -> pathlib.Path:
        """One output, in the directory of the stage that wrote it."""
        return where[wrote[suffix]] / f"{stem}{suffix}"

    manifest = {r["suffix"]: r for r in _tsv(OUT / "output-manifest.tsv")}
    ref_fit = json.loads((OUT / "hel1_mapping.json").read_text(encoding="utf-8"))
    ref_traces = {r["key"]: r["value"] for r in _tsv(OUT / "traces-header.tsv")}
    ref_header, ref_spot_count = _spots_shape(OUT / "hel1_spotf_spots.csv")
    rows: list[Verdict] = []

    def predicted(stage, tier, subject) -> str:
        return predictions.get((stage, tier, subject), _PASS).verdict

    def row(stage, tier, subject, ok, expected, actual, rule):
        rows.append(Verdict(stage, tier, subject, "pass" if ok else "fail",
                            predicted(stage, tier, subject), expected, actual, rule))

    def absent(stage, tier, subject, rule):
        rows.append(Verdict(stage, tier, subject, "missing",
                            predicted(stage, tier, subject), "the file", "absent", rule))

    # -- tier 1, structural, per stage ---------------------------------------------
    for stage in (1, 2, 3):
        want = [s for st, s, _ in MANIFEST if st == stage]
        have = [s for s in want if found(s).exists()]
        gone = " ".join(s for s in want if s not in have)
        row(stage, "structural", "files", len(have) == len(want),
            f"{len(want)} files", f"{len(have)} files" + (f" (missing {gone})" if gone else ""),
            "the stage's output list")

    mapping_path = found("_mapping.json")
    if mapping_path.exists():
        fit = json.loads(mapping_path.read_text(encoding="utf-8"))
        # The dimensions and the *target* landmarks, which are derivable from the dimensions
        # alone and so must be identical. The source points are the fit and are tier 3's.
        def shape(m):
            pts = " ".join(f"({float(x):g},{float(y):g})" for x, y in m["target points"][:3])
            return f'{m["image width"]}x{m["image height"]} {pts}'
        row(1, "structural", "_mapping.json", shape(fit) == shape(ref_fit),
            shape(ref_fit), shape(fit), "dimensions and the derived target landmarks")
    else:
        absent(1, "structural", "_mapping.json", "dimensions and the derived target landmarks")

    spots_path = found("_spotf_spots.csv")
    port_spot_count = None
    if spots_path.exists():
        header, port_spot_count = _spots_shape(spots_path)
        row(2, "structural", "_spotf_spots.csv",
            (header, port_spot_count) == (ref_header, ref_spot_count),
            f"{ref_header} x{ref_spot_count}", f"{header} x{port_spot_count}",
            "columns and spot count, against the reference")
    else:
        absent(2, "structural", "_spotf_spots.csv",
               "columns and spot count, against the reference")

    traces_path = found(".traces")
    port_molecules = None
    if traces_path.exists():
        frames, port_molecules, body = _traces_shape(traces_path)
        expect = (int(ref_traces["n_frames_int32_le"]), int(ref_traces["molecules_int16_le"]),
                  int(ref_traces["body_bytes"]))
        row(3, "structural", ".traces", (frames, port_molecules, body) == expect,
            f"{expect[0]}/{expect[1]}/{expect[2]}b", f"{frames}/{port_molecules}/{body}b",
            "header frames/molecules and body length, against the reference")
        row(3, "structural", ".traces body", body == frames * port_molecules * 4,
            f"{frames * port_molecules * 4}b", f"{body}b",
            "the header's own arithmetic: frames x molecules x 2 traces x int16")
    else:
        absent(3, "structural", ".traces",
               "header frames/molecules and body length, against the reference")
        absent(3, "structural", ".traces body", "the header's own arithmetic")

    # The check that survives data the reference has never seen: 199 is recorded twice, in
    # two files neither of which knows the other, so this is the port against *itself*.
    if port_spot_count is not None and port_molecules is not None:
        row(3, "structural", "_spotf_spots.csv vs .traces", port_spot_count == port_molecules,
            f"{port_spot_count} == {port_spot_count}", f"{port_spot_count} == {port_molecules}",
            "the port's own two files agree on the molecule count")
    else:
        absent(3, "structural", "_spotf_spots.csv vs .traces",
               "the port's own two files agree on the molecule count")

    # -- tier 2, bytes -------------------------------------------------------------
    for stage, suffix, _why in MANIFEST:
        if suffix == "_mapping.json":
            continue                        # no bytes to compare — tier 3 is its bar
        expected = manifest[suffix]["canonical_sha256"]
        path = found(suffix)
        if not path.exists():
            absent(stage, "bytes", suffix, "canonical_sha256")
            continue
        # Against the directory the file was **written into**, which under `--per-stage` is that
        # stage's subdirectory and not the root. Canonicalising against the root would leave
        # `stage2\` behind in the two path-bearing outputs' bytes.
        canonical = _canonicalise(path.read_bytes(), where[wrote[suffix]])
        if _PATHISH.search(canonical):
            row(stage, "bytes", suffix, False, expected,
                "a path survived canonicalising — is --compare's directory the one "
                "the outputs were written into?", "canonical_sha256")
            continue
        got = _digest(canonical)
        if got != expected and suffix in _NOT_COMPARABLE:
            row(stage, "bytes", suffix, False, expected,
                f"{got[:16]}… — {_NOT_COMPARABLE[suffix]}", "canonical_sha256")
            continue
        row(stage, "bytes", suffix, got == expected, expected, got, "canonical_sha256")

    # -- tier 3, the fit, which has no bytes ---------------------------------------
    spots = reference_spots()
    rule = f"at least {FIT_BAR} of {len(spots)} spots on the same (int)"
    if mapping_path.exists():
        agree = spots_on_the_same_int(
            spots, affine_from_mapping(json.loads(mapping_path.read_text(encoding="utf-8"))),
            affine_from_mapping(ref_fit))
        row(1, "fit", "_mapping.json", agree >= FIT_BAR,
            f">= {FIT_BAR} of {len(spots)}", f"{agree} of {len(spots)}", rule)
    else:
        absent(1, "fit", "_mapping.json", rule)

    order = {"structural": 0, "bytes": 1, "fit": 2}
    rows.sort(key=lambda r: (r.stage, order[r.tier]))
    red = [r for r in rows if r.verdict != "pass"]
    print(f"{len(rows)} rows, {len(rows) - len(red)} pass, {len(red)} not", file=out)
    for r in red:
        licensed = "" if r.predicted == "pass" else f" (predicted {r.predicted})"
        print(f"  {r.stage} {r.tier:10s} {r.subject:24s} {r.verdict}{licensed}: {r.actual}",
              file=out)
    # The line that is the restated definition of done: a table of reds every one of which was
    # predicted is the deliverable, and one green row nobody predicted is a finding.
    off = [r for r in rows if not agrees(r.verdict, r.predicted)]
    print(f"{len(rows) - len(off)} of {len(rows)} rows agree with their prediction", file=out)
    for r in off:
        print(f"  ! {r.stage} {r.tier:10s} {r.subject:24s} says {r.verdict}, "
              f"predicted {r.predicted}", file=out)
    return rows


def write_table(rows: list[Verdict], label: str, mode: Round, provenance=None) -> None:
    """The round's table, plus the env file that dates it and says what it was judged against.

    `label` is the operator's, because the tool genuinely cannot tell: a directory of outputs
    carries no record of what wrote it, which is the same property that lets this arm judge a
    port without importing one. The *path* is deliberately not recorded — this file is
    committed, and a run directory is exactly where `tools/redaction_sweep.py`'s leak comes
    from. `provenance` is the round's stamp where there is one, so the committed table carries
    the vintage the comparator refused to merge across.
    """
    lines = ["\t".join(VERDICT_COLUMNS)]
    lines += ["\t".join(str(c) for c in r) for r in rows]
    mode.table.write_text("\n".join(lines) + "\n", encoding="utf-8")

    tally = {}
    for r in rows:
        tally[r.verdict] = tally.get(r.verdict, 0) + 1
    mode.env.write_text(
        "key\tvalue\n"
        f"produced\t{datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d')}\n"
        f"compared\t{label}\n"
        # `mode` and not `round`: the stamp `provenance` carries is keyed `round`, and two
        # values under one key one line apart is `CONTEXT.md`'s ninety-first caution — which
        # this file's own predictions exist to satisfy, and which caught this on its first run.
        f"mode\t{mode.flag.lstrip('-')}\n"
        f"reference_manifest_sha256\t{_digest((OUT / 'output-manifest.tsv').read_bytes())}\n"
        f"fit_bar\t{FIT_BAR}\n"
        f"rows\t{len(rows)}\n"
        + "".join(f"{k}\t{v}\n" for k, v in sorted(tally.items()))
        + f"predicted_not_pass\t{sum(r.predicted != 'pass' for r in rows)}\n"
        f"agree\t{sum(agrees(r.verdict, r.predicted) for r in rows)}\n"
        + "".join(f"{k}\t{v}\n" for k, v in sorted((provenance or {}).items())),
        encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    door = ap.add_mutually_exclusive_group(required=True)
    door.add_argument("--run",
                      help="the throwaway directory tools/smfret_reference.js wrote into")
    door.add_argument("--compare",
                      help="a directory of a port's outputs, judged against the reference")
    ap.add_argument("--stem", default="hel1", help="the input's name without .tif")
    ap.add_argument("--label", default="unlabelled",
                    help="what --compare was pointed at, for the committed env file; the "
                         "tool cannot tell, because a directory of outputs does not say "
                         "what wrote it")
    # **Required, and never inferred from the directory.** Each round has one committed home and
    # its own predictions, and a directory of outputs does not say which round produced it — the
    # same reason `--label` exists. #128 established that a `--compare` reading its mode off the
    # contents it found would be doing the one thing this tool must not do.
    which = ap.add_mutually_exclusive_group()
    which.add_argument("--per-stage", action="store_true",
                      help="the directory is a root of stage1|stage2|stage3 from one stamped "
                           "round; each row is judged in the subdirectory that wrote it. "
                           f"Writes {VERDICT.name} — the bar")
    which.add_argument("--end-to-end", action="store_true",
                      help="the directory is one end-to-end run, where each stage read what "
                           f"the last one wrote. Writes {SMOKE.name} — the witness")
    args = ap.parse_args()
    where = pathlib.Path(args.run or args.compare)
    if not where.is_dir():
        print(f"not a directory: {where}", file=sys.stderr)
        return 2
    if args.run:
        return build(where, args.stem)
    if not (args.per_stage or args.end_to_end):
        print("--compare needs --per-stage or --end-to-end. The two rounds have different "
              "predictions and different committed tables, and a directory of outputs does "
              "not say which one produced it", file=sys.stderr)
        return 2
    mode = PER_STAGE if args.per_stage else END_TO_END
    try:
        rows = compare(where, args.stem, per_stage=mode.per_stage,
                       predictions=mode.predictions)
    except ValueError as refused:
        print(refused, file=sys.stderr)
        return 2
    write_table(rows, args.label, mode,
                round_stamp(where) if mode.per_stage else None)
    print(f"wrote {mode.table.name} and {mode.env.name}")
    return 0 if all(agrees(r.verdict, r.predicted) for r in rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
