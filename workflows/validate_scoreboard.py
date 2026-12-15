"""Validate a workflows scoreboard.json against the expected step set.

The expected steps come from ``workflows.run.step_names`` over ``defs.WORKFLOWS``
(run.py:606-612, probes "7L" included), so no total is hardcoded.  The only
non-pass outcomes allowed are the four named ones below.

    python workflows/validate_scoreboard.py path/to/scoreboard.json
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:      # same bootstrap as workflows/run.py:40-45
    sys.path.insert(0, str(REPO_ROOT))

from workflows import run as _run

NEEDS_NETWORK = [("1", 0)]
UNGRADED = [("3", 12), ("3", 20)]
REFUSED = ("9", 35)
REFUSED_NAME = "compr/jpeg.tif"
_COMPRESSION_7 = re.compile(r"TIFF compression 7\b|compression(?: code)?\s*7\b", re.I)
_IJ1_JPEG = re.compile(r"ij1|jpeg", re.I)
BAD_OUTCOMES = ("wrong", "error", "absent", "blocked", "timeout", "options-unverified")


def expected_steps() -> list[tuple[str, int, str]]:
    """Every (wf, idx, name) the runner emits, derived from defs.WORKFLOWS."""
    defs = _run._import_defs()
    out = []
    for wf_id in sorted(defs.WORKFLOWS):
        out += [(w, i, n) for w, i, n, _ in _run.step_names(wf_id)]
    return out


def _fmt(key) -> str:
    return f"{key[0]}.{key[1]}"


def validate_scoreboard_data(data) -> list[str]:
    if not isinstance(data, dict):
        return ["scoreboard is not a JSON object"]
    steps = data.get("steps")
    if not isinstance(steps, list):
        return ["scoreboard has no 'steps' list"]
    errs: list[str] = []
    rows: dict = {}
    for n, r in enumerate(steps):
        if not isinstance(r, dict) or "wf" not in r or "idx" not in r:
            errs.append(f"row {n}: no usable wf/idx")
            continue
        raw_wf, raw_idx = r["wf"], r["idx"]
        if (
            not isinstance(raw_wf, str)
            or not raw_wf
            or not isinstance(raw_idx, int)
            or isinstance(raw_idx, bool)
        ):
            errs.append(f"row {n}: no usable wf/idx")
            continue
        key = (raw_wf, raw_idx)
        if key in rows:
            errs.append(f"duplicate step {_fmt(key)}")
            continue
        rows[key] = r
    expected = expected_steps()
    expected_keys = {(w, i) for w, i, _ in expected}
    for w, i, _ in expected:
        if (w, i) not in rows:
            errs.append(f"missing step {_fmt((w, i))}")
    for key in rows:
        if key not in expected_keys:
            errs.append(f"unexpected step {_fmt(key)}")
    total = len(expected)
    graded = total - len(NEEDS_NETWORK) - len(UNGRADED)
    expected_pass = graded - 1
    counts = {"pass": 0}
    for key, r in rows.items():
        if key not in expected_keys:
            continue
        oc = r.get("outcome")
        if oc not in _run.OUTCOMES:
            errs.append(f"step {_fmt(key)}: unrecognized outcome {oc!r}")
            continue
        counts[oc] = counts.get(oc, 0) + 1
        if oc in BAD_OUTCOMES:
            errs.append(f"step {_fmt(key)}: outcome {oc!r}")
        elif key in NEEDS_NETWORK:
            if oc != "needs-network":
                errs.append(f"step {_fmt(key)}: must be 'needs-network', is {oc!r}")
        elif key in UNGRADED:
            if oc != "ungraded":
                errs.append(f"step {_fmt(key)}: must be 'ungraded', is {oc!r}")
        elif key == REFUSED:
            if oc != "refused":
                errs.append(f"step {_fmt(key)}: must be 'refused', is {oc!r}")
            else:
                if REFUSED_NAME not in str(r.get("name", "")).lower():
                    errs.append(f"step {_fmt(key)}: name lacks {REFUSED_NAME!r}")
                msg = str(r.get("message", ""))
                if not (_COMPRESSION_7.search(msg) and _IJ1_JPEG.search(msg)):
                    errs.append(f"step {_fmt(key)}: refusal message is not the "
                                f"TIFF compression 7 refusal: {msg!r}")
        elif oc in ("needs-network", "ungraded", "refused"):
            errs.append(f"step {_fmt(key)}: outcome {oc!r} not allowed here")
        elif oc != "pass":
            errs.append(f"step {_fmt(key)}: expected 'pass', is {oc!r}")
    if not errs and counts.get("pass", 0) != expected_pass:
        errs.append(f"pass count {counts.get('pass', 0)} != {expected_pass}")
    return errs


def validate_scoreboard_file(path) -> list[str]:
    try:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"cannot read {path}: {e}"]
    return validate_scoreboard_data(data)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if len(argv) != 1:
        print("usage: validate_scoreboard.py SCOREBOARD.json", file=sys.stderr)
        return 2
    errs = validate_scoreboard_file(argv[0])
    if errs:
        for e in errs:
            print(e, file=sys.stderr)
        print(f"workflows: scoreboard INVALID ({len(errs)} violation(s))", file=sys.stderr)
        return 1
    total = len(expected_steps())
    graded = total - len(NEEDS_NETWORK) - len(UNGRADED)
    ids = lambda ks: ",".join(_fmt(k) for k in ks)  # noqa: E731
    print(f"workflows: {graded - 1}/{graded} graded passed ({total} total; "
          f"refused=1 [{_fmt(REFUSED)}], needs-network={len(NEEDS_NETWORK)} "
          f"[{ids(NEEDS_NETWORK)}], ungraded={len(UNGRADED)} [{ids(UNGRADED)}])")
    return 0


if __name__ == "__main__":
    sys.exit(main())
