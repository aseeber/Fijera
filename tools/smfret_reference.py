"""Turn a completed smFRETanalyzer reference run into the committed reference.

[#79](https://github.com/aseeber/PyFiji/issues/79) is the ticket: the Java plugin's own
output on the author's own test file, as the reference
[map #77](https://github.com/aseeber/PyFiji/issues/77)'s port is asserted against. The run
itself is `tools/smfret_reference.js`, driven inside the team's Fiji; this packages what it
produced, and the two halves are separate on purpose — a launch is expensive and this is
re-runnable against a run directory that already exists.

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

WHAT IS WORTH MOST HERE
=======================
`_mapping.json` is 253 bytes, holds no path, and is **TurboReg's affine fit** — the one
call site [#83](https://github.com/aseeber/PyFiji/issues/83) identified as computing a
number no ij1 row could have, and therefore [#84](https://github.com/aseeber/PyFiji/issues/84)'s
whole subject. Its `target points` are derivable from the image dimensions alone; its
`source points` are the only numbers in the entire reference that no reading of ij1 could
predict.
"""
from __future__ import annotations

import argparse
import hashlib
import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "wayfinder" / "smfret-reference"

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

    Measured on the `.h5` #79 produced: **two** fields carry paths, `spot-json-file` and
    `spot-json-file-contents` — the latter being the finding JSON's verbatim text, which is
    why one rule covers both files. Everything else in it (`target-traces`,
    `source-traces`, `spots-fields`, `background-average-n-frames`) is path-free.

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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--run", required=True,
                    help="the throwaway directory tools/smfret_reference.js wrote into")
    ap.add_argument("--stem", default="hel1", help="the input's name without .tif")
    args = ap.parse_args()
    run = pathlib.Path(args.run)
    if not run.is_dir():
        print(f"not a directory: {run}", file=sys.stderr)
        return 2
    return build(run, args.stem)


if __name__ == "__main__":
    raise SystemExit(main())
