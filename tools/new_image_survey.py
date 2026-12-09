"""Diff PyFiji's `new_image`, `ij.create_image` and `java_random` against ij1's own answers.

    python tools/new_image_survey.py --compare

Reads the three tables `tools/new_image_reference.js` writes —
`docs/wayfinder/new-image-reference.tsv` (878 windowless rows),
`new-image-dialog.tsv` (43 rows of `showDialog` under macro options) and
`new-image-oom.tsv` (28 rows of `createStack`'s out-of-memory arm and
`ImageStack.trim`) — and rebuilds every row through PyFiji, cell for cell.
`tests/test_new_image.py` runs this and asserts the count.

WHAT IS COMPARED AND WHAT IS JOINED ON
======================================

#92's rule is **recipe against reading**, not input against output: a value the harness
constructs needs no checking and a value it asks the subject for is an answer wherever it sits
in the row. So `group`, `door`, `arg`, `bd`, `fill`, `opts`, `seed`, `w`, `h` and `slices` are
the join — the harness chose them — and everything else is diffed, including `title` (which
`createImage` merely passes through, and a pass-through can be dropped).

Three columns are dropped by rule rather than by row, each with the reason at
`DROPPED_COLUMNS`; five cells diverge by decision and are listed in `KNOWN_DIVERGENCES`. A
divergence that is merely tolerated becomes a divergence nobody remembers.

WHY `ipclass` IS COMPARED WHEN PyFiji HAS NO PROCESSOR CLASSES
=============================================================

PyFiji stores a plane as a numpy array (ADR 0007), so there is no `ByteProcessor` to name. The
column is compared anyway because the *mapping* is the assertion: three of the four names
follow from the image type, and the fourth is a **fork** —
`IntProcessor` against `ColorProcessor` over the same packed `int[]`, decided by
`ImagePlus.signed_int`. That fork is the one thing #93 had to add to the data model, so a
column that could not see it would leave the addition unasserted.
"""
from __future__ import annotations

import argparse
import collections
import contextlib
import csv
import hashlib
import pathlib
import struct
import sys
import threading

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import (byte_processor, image_plus, image_processor,  # noqa: E402
                        image_stack, java_random, macro, new_image, strict_math)
from pyfiji.ij1 import ij as ij_module                                              # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                               # noqa: E402

WAYFINDER = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
REFERENCE = WAYFINDER / "new-image-reference.tsv"
DIALOG = WAYFINDER / "new-image-dialog.tsv"
OOM = WAYFINDER / "new-image-oom.tsv"
ENV = WAYFINDER / "new-image-env.tsv"

#: The harness's own choices — what a row *asked for*. Joined on, never diffed.
#:
#: `title` is here **and** in `RESULT_COLUMNS`, which is not a contradiction: the harness chose
#: it and the subject answered with it, so it is recipe on the way in and a reading on the way
#: out. Leaving it off the recipe side cost 34 wrong diffs on the first run, because the groups
#: pass four different titles and the mirror had no way to know which.
INPUT_COLUMNS = ("group", "door", "arg", "title", "bd", "fill", "opts", "seed",
                 "w", "h", "slices", "note")

#: Everything the subject answered.
RESULT_COLUMNS = ("outcome", "title", "type", "bits", "size", "dims",
                  "stacksize", "imgstacksize", "hyper", "openhyper", "composite", "mode",
                  "luts", "ipclass", "range", "iprange", "palette", "invlut",
                  "out_md5", "slices_md5", "firstrow", "signedint", "labels", "position",
                  "changes", "calfunc", "calcoeff", "calunit", "calorigin",
                  "log", "error", "answer")

#: **Three columns dropped by a rule over the row's own data, never by a list of row numbers**
#: — #87's habit, so a specimen added next year is covered.
#:
#: `answer` on a `THREW` row is the JVM's own exception wording, and matching it would be
#: asserting Java's `IllegalArgumentException` spelling rather than PyFiji's behaviour. The
#: `outcome` column already says the call failed and the `at …:line` half of ij1's cell already
#: named where; the named tests in `test_new_image.py` pin the two throws that matter.
THREW_COLUMNS = tuple(c for c in RESULT_COLUMNS if c != "answer")

#: Five cells PyFiji is expected to disagree on, each keyed `(group, note, column)` and printed
#: as a named line by `--compare`.
KNOWN_DIVERGENCES = {
    ("mem", "overflows", "error"): (
        "`createStack`'s Insufficient Memory message interpolates `available/(1024*1024)` "
        "and `IJ.freeMemory()` (`NewImage.java:60-66`), and those two numbers come from a "
        "**different ceiling** on each side: ij1 reads `-Xmx` through `ij.Memory` and "
        "`IJ.max_memory` reports physical RAM, because Python has no heap limit (its own "
        "docstring says so). The reference masks every run of digits, so what survives is "
        "the message's shape — and `freeMemory`'s `(<1%)` arm makes even that ambient. "
        "`outcome` is what the rows are for and it is compared: the 8-bit and RGB rows "
        "answer NULL and the 16- and 32-bit ones raise, which is the defect at "
        "`:305`/`:354`."),
    ("oom", "nocheck", "answer"): (
        "`createStack`'s `catch(OutOfMemoryError)` (`:114-117`) has no PyFiji equivalent: "
        "there is no JVM heap, numpy raises `MemoryError`, and a `MemoryError` is not an "
        "`Error` ij1 would catch. The reference's own env table says these rows are "
        "evidence about a *stated heap* rather than about a rule — at -Xmx64m one of them "
        "came out of Nashorn's class writer — so the arm is a declared divergence and "
        "`ImageStack.trim`'s arithmetic, which is the rule, is compared exactly in the "
        "`trim` group."),
    ("signed", "UNSEEDABLE", "out_md5"): (
        "`NewImage.fillNoiseInt` (`NewImage.java:265-271`) draws from `new Random()` — a "
        "generator it constructs itself, seeded from the clock, with no `setSeed` reachable "
        "from any door. The reference marks these rows `UNSEEDABLE` for that reason. So the "
        "ij1 cell is a digest of one unrepeatable draw: ij1 itself would not reproduce it on "
        "a second run, and a cell no second run of the *subject* can match is not a "
        "comparison. Everything about the row that is a rule — `outcome`, `ipclass` "
        "(`IntProcessor`, the `signed_int` fork), `bits`, `dims`, `range`, `signedint` — is "
        "compared exactly; `test_new_image.py` pins the arm's shape (int-width plane, "
        "per-slice draw) by hand. (batch 2026-12-09 W1-W3)"),
    ("signed", "UNSEEDABLE", "slices_md5"): (
        "Same unseeded `new Random()` as `out_md5` above, per slice."),
    ("signed", "UNSEEDABLE", "firstrow"): (
        "Same unseeded `new Random()` as `out_md5` above, as raw ints."),
}


#: The groups whose door does not answer an `ImagePlus`, so that `title` and the other
#: image-shaped columns are not theirs to answer. `getfill` and `getsize` are pure statics,
#: `random` is the generator, `trim` and `stackcreate` answer an `ImageStack`, and `prefs` is a
#: `Properties`.
NO_IMAGE_GROUPS = frozenset({"getfill", "getsize", "random", "trim", "stackcreate", "prefs",
                             "strictlog", "bpnoise"})


def group_has_no_image(row: dict[str, str]) -> bool:
    return row["group"] in NO_IMAGE_GROUPS


def read_rows(path: pathlib.Path) -> list[dict[str, str]]:
    if not path.exists():
        raise SystemExit(f"no reference at {path} — run the jjs step first")
    # `quoting=csv.QUOTE_NONE` because the jjs harness never quotes or escapes a cell: it
    # joins with `\t` and prints. The default `QUOTE_MINIMAL` reader does treat `"` as a
    # quote character, and that is not a cosmetic difference — `labelHyperstack` labels a
    # plane `"1,1,1"` **with the quotes** (`HyperStackMaker.java:168`), so the `ij7` `labels`
    # cell `"1,1,1"|"1,2,1"` came back as `1,1,1|"1,2,1"`: the reader ate the first pair and
    # left the rest, because only a leading `"` opens a field. Over the whole reference this
    # one flag changes exactly those three cells. (batch 2026-12-09 W1-W3)
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def read_env() -> dict[str, str]:
    with ENV.open(encoding="utf-8", newline="") as fh:
        return {r["key"]: r["value"] for r in csv.DictReader(fh, delimiter="\t")}


def _js(x) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number — `measuring.md` §1."""
    x = float(x)
    if x != x:
        return "NaN"
    if x in (float("inf"), float("-inf")):
        return "Infinity" if x > 0 else "-Infinity"
    if x == int(x) and abs(x) < 1e21:
        return str(int(x))
    return repr(x)


def _js_pixel(v, image_type) -> str:
    """One pixel as Nashorn printed it out of a Java array — **signed, per element type**.

    `st.getPixels(z)[i]` in Nashorn hands back a JS number converted from the array's own
    element type, and three of the four are **signed**: `byte`, `short` and `int`. So a white
    8-bit pixel prints `-1` and an opaque black RGB one prints `-16777216`. Only the float
    array prints what numpy would.
    """
    if image_type == image_plus.GRAY32:
        return _js(v)
    if image_type in (image_plus.GRAY8, image_plus.COLOR_256):
        return str(int(np.int8(np.uint8(v))))
    if image_type == image_plus.GRAY16:
        return str(int(np.int16(np.uint16(v))))
    return str(int(np.int32(np.uint32(v))))


def _md5(b: bytes) -> str:
    return hashlib.md5(b, usedforsecurity=False).hexdigest()


def _plane_bytes(arr) -> bytes:
    """The bytes the reference's `ByteBuffer` holds — little-endian, C order."""
    return np.ascontiguousarray(arr).tobytes()


def _volume(imp):
    """Every plane in stack order, as a `(depth, h, w)` array.

    `imp.planes` is canonical `(nT, nZ, nC, H, W)` and ij1's stack order is c fastest then z
    then t, which is exactly C order over those axes — so a reshape is the flattening, and
    `image_plus.stack_index`'s own derivation is why (ADR 0007).
    """
    nT, nZ, nC, h, w = imp.planes.shape
    return np.stack([imp.plane(c=c + 1, z=z + 1, t=t + 1)
                     for t in range(nT) for z in range(nZ) for c in range(nC)])


def _stack_cells(volume, image_type) -> dict[str, str]:
    if volume.size == 0 or volume.shape[1] == 0 or volume.shape[2] == 0:
        return {"out_md5": "empty", "slices_md5": "empty", "firstrow": "empty"}
    return {
        "out_md5": _md5(_plane_bytes(volume)),
        "slices_md5": "|".join(_md5(_plane_bytes(p))[:8] for p in volume),
        "firstrow": ",".join(_js_pixel(v, image_type)
                             for v in volume[0][0][:min(volume.shape[2], 18)]),
    }


#: The four processor classes `ImageStack.getProcessor` builds (`:315-325`), plus the
#: `IntProcessor` fork at `:320-323`. Not a PyFiji concept — see the module docstring on why the
#: column is compared anyway.
IP_CLASS = {image_plus.GRAY8: "ByteProcessor", image_plus.COLOR_256: "ByteProcessor",
            image_plus.GRAY16: "ShortProcessor", image_plus.GRAY32: "FloatProcessor",
            image_plus.COLOR_RGB: "ColorProcessor"}


def _palette_cell(imp) -> str:
    """The reference's `palette` cell: `idx<n>:<md5[:8]> r,g,b->r,g,b`, or `direct:…`.

    **A `ColorProcessor` has no palette and an `IntProcessor` has the grey ramp**, which is the
    one observable `ImagePlus.signed_int` decides — `IntProcessor`'s constructor calls
    `makeDefaultColorModel()` (`IntProcessor.java:20`) where `ColorProcessor` leaves a
    `DirectColorModel`. PyFiji always holds a `Lut`, so the fork is read off the flag rather
    than off the store.
    """
    if imp.image_type == image_plus.COLOR_RGB and not imp.signed_int:
        return "direct:DirectColorModel"
    palette = np.ascontiguousarray(imp.color_model.palette, dtype=np.uint8)
    n = palette.shape[0]
    raw = np.concatenate([palette[:, 0], palette[:, 1], palette[:, 2]]).tobytes()
    first, last = palette[0], palette[-1]
    return (f"idx{n}:{_md5(raw)[:8]} "
            f"{first[0]},{first[1]},{first[2]}->{last[0]},{last[1]},{last[2]}")


def _luts_cell(imp) -> str:
    if not imp.composite:
        return "-"
    out = []
    for lut in imp.luts:
        raw = np.concatenate([lut.palette[:, 0], lut.palette[:, 1],
                              lut.palette[:, 2]]).tobytes()
        lo = 0.0 if lut.min is None else lut.min
        hi = 0.0 if lut.max is None else lut.max
        out.append(f"{_md5(raw)[:8]}@{_js(lo)}:{_js(hi)}")
    return "|".join(out)


def _cal_cells(cal) -> dict[str, str]:
    coeff = cal.coefficients
    return {
        "calfunc": str(cal.function),
        "calcoeff": "-" if coeff is None else ",".join(_js(c) for c in coeff),
        "calunit": f"{cal.value_unit}/{cal.unit}",
        "calorigin": (f"{_js(cal.x_origin)},{_js(cal.y_origin)}"
                      f"@{_js(cal.pixel_width)},{_js(cal.pixel_height)}"),
    }


def _labels_cell(imp) -> str:
    n = imp.stack_size()
    labels = imp.slice_labels or [None] * n
    return "|".join("~" if labels[i] is None else str(labels[i]).replace("\n", " ")
                    for i in range(n))


def image_cells(imp) -> dict[str, str]:
    """Every column the reference records off a created `ImagePlus`."""
    if imp is None:
        return {"outcome": "NULL"}
    volume = _volume(imp)
    lo, hi = imp.display_range()
    cells = {
        "outcome": "OK",
        "title": imp.title,
        "type": str(imp.image_type),
        "bits": str(imp.bit_depth()),
        "size": f"{imp.width}x{imp.height}",
        "dims": f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}",
        "stacksize": str(imp.stack_size()),
        "imgstacksize": str(imp.stack_size()),
        "hyper": "true" if imp.is_hyperstack() else "false",
        "openhyper": "true" if imp.open_as_hyperstack else "false",
        "composite": "true" if imp.composite else "false",
        "mode": str(imp.display_mode) if imp.composite else "-",
        "luts": _luts_cell(imp),
        "ipclass": ("IntProcessor" if imp.signed_int else IP_CLASS[imp.image_type]),
        "range": f"{_js(lo)}/{_js(hi)}",
        # **PyFiji has one display-range store where ij1 has three** (ADR 0007), so `iprange`
        # is the same cell. That is not a free pass: #94 measured a composite whose
        # `getDisplayRangeMin()` and `getProcessor().getMin()` disagree, so the two columns
        # being equal here is a claim the reference can falsify, and on these rows it does not.
        "iprange": f"{_js(lo)}/{_js(hi)}",
        "palette": _palette_cell(imp),
        "invlut": "true" if _is_inverted(imp) else "false",
        # **The stack's flag, not the image's** — they disagree, which is the point.
        # `ImageStack.signedInt` is set only by `createStack`, i.e. only for `slices>1`, so a
        # single-plane signed-int image has `imp.signed_int` true and this false.
        # `image_stack.stack_of` is `imp.getStack()` and it caches, so reading it here is the
        # same object `create_stack` set the option on.
        "signedint": "true" if image_stack.stack_of(imp).signed_int else "false",
        "labels": _labels_cell(imp),
        "position": (f"{imp.position[0]},{imp.position[1]},{imp.position[2]}"
                     f"@{imp.current_slice}"),
        "changes": "false",
    }
    cells.update(_stack_cells(volume, imp.image_type))
    cells.update(_cal_cells(imp.calibration))
    return cells


def _is_inverted(imp) -> bool:
    """`ImageProcessor.isInvertedLut` (`:299-319`) — the palette runs down rather than up.

    ij1 scans for `reds[0]>reds[255]`; the whole-palette form here is the same question on a
    grey ramp and its reverse, which is all `NewImage` produces. An RGB image answers false
    because it has no `IndexColorModel` at all.
    """
    if imp.image_type == image_plus.COLOR_RGB and not imp.signed_int:
        return False
    palette = imp.color_model.palette
    return bool(palette[0][0] > palette[-1][0])


def _seed(row: dict[str, str]) -> None:
    if row["seed"] not in ("-", ""):
        image_processor.set_random_seed(float(row["seed"]))


def _reset_world() -> None:
    """Drain the two channels a row can write, so a cell is this row's and not the last one's."""
    ij_module.IJ.get_error_message()
    ij_module.IJ.logs.clear()
    macro.reset_abort()


def _log_cells() -> dict[str, str]:
    """`log` and `error`, with the reference's own masking applied to the second.

    The mask is `[0-9]+ -> #` over the whole cell (see the reference's `readError`), so the
    Insufficient Memory message's shape survives and one desktop's heap does not.
    """
    import re

    err = ij_module.IJ.get_error_message()
    logs = [ln for ln in ij_module.IJ.logs if not ln.startswith("<<error>>")]
    return {
        "log": "\\n".join(logs) if logs else "-",
        "error": "-" if err is None else re.sub(r"[0-9]+", "#",
                                               str(err).replace("\n", "\\n")),
    }


# ---------------------------------------------------------------------------
# One handler per group. Each returns the result cells, or raises to be recorded as THREW.
# ---------------------------------------------------------------------------

def _row_create(row):
    return new_image.create_image(row["title"], int(row["w"]), int(row["h"]),
                                  int(row["slices"]), int(row["bd"]), int(row["opts"]))


def _row_ij5(row):
    return ij_module.IJ.create_image(row["title"], row["arg"], int(row["w"]),
                                    int(row["h"]), int(row["slices"]))


def _row_ij4(row):
    return ij_module.IJ.create_image(row["title"], int(row["w"]), int(row["h"]),
                                    int(row["slices"]), int(row["bd"]))


def _row_ij7(row):
    c, z, t = (int(v) for v in row["slices"].split("/"))
    return ij_module.IJ.create_image_hyperstack(row["title"], row["arg"], int(row["w"]),
                                               int(row["h"]), c, z, t)


def _row_hyperbd(row):
    c, z, t = (int(v) for v in row["slices"].split("/"))
    return ij_module.IJ.create_hyper_stack(row["title"], int(row["w"]), int(row["h"]),
                                          c, z, t, int(row["bd"]))


GROUP_DOORS = {
    "create": _row_create, "signed": _row_create, "odd": _row_create,
    "mem": _row_create, "noise": _row_create,
    "ij5": _row_ij5, "ij4": _row_ij4, "ij7": _row_ij7, "hyperbd": _row_hyperbd,
}

#: **The `oom` group is not driven, and the reason is not cost.** Its rows are
#: `CHECK_AVAILABLE_MEMORY`-off requests for 512x512x2000 and larger, measured in a 256 MB JVM
#: so that `createStack`'s `catch(OutOfMemoryError)` (`:114-117`) could be reached at all. PyFiji
#: has no heap ceiling to reach it *with*: `IJ.max_memory` reports physical RAM and numpy raises
#: `MemoryError`, which is not an `Error` ij1 would catch — so driving them would allocate
#: gigabytes to measure an arm that does not exist here. The reference's own env table says those
#: rows are evidence about a stated heap and not about a rule.
#:
#: The **rule** in that table is `ImageStack.trim`, and it is compared exactly over all twelve
#: slice counts. Refusing by name rather than skipping silently is what keeps the two apart.
OOM_REFUSAL = (
    "createStack's catch(OutOfMemoryError) (NewImage.java:114-117) — PyFiji has no JVM heap "
    "to exhaust: IJ.max_memory reports physical RAM and numpy raises MemoryError, which is "
    "not an Error ij1 catches. docs/wayfinder/new-image-oom.tsv's `trim` rows carry the one "
    "rule in that arm and are compared.")


def pyfiji_row(row: dict[str, str]) -> dict[str, str]:
    """PyFiji's answer to one reference row, in the reference's own columns."""
    group = row["group"]
    if group == "getfill":
        return {"outcome": "OK", "answer": str(new_image.get_fill(int(row["opts"]))),
                "log": "-", "error": "-"}
    if group == "getsize":
        _reset_world()
        answer = new_image.get_size(int(row["w"]), int(row["h"]))
        return {"outcome": "OK", "answer": str(answer), **_log_cells()}
    if group == "random":
        return _row_random(row)
    if group == "strictlog":
        # The input is a raw bit pattern, so the row is exactly the double it means rather than
        # whatever a decimal literal rounds to. `note` carries ij1's *other* option —
        # `Math.log`, which the JLS gives a 1 ulp licence — and is not compared: it is evidence
        # about which of the two a transcription has to follow, not about this one.
        raw = int(row["firstrow"], 16)
        x = struct.unpack("<d", struct.pack("<Q", raw))[0]
        return {"outcome": "OK", "firstrow": row["firstrow"],
                "answer": _bits(strict_math.log(x)), "log": "-", "error": "-"}
    if group == "bpnoise":
        return _row_bpnoise(row)
    if group == "trim":
        stack = image_stack.create(int(row["w"]), int(row["h"]), int(row["slices"]), 8)
        before = stack.size()
        stack.trim()
        return {"outcome": "OK", "stacksize": str(stack.size()),
                "answer": f"{before}->{stack.size()}", "log": "-", "error": "-"}
    if group == "stackcreate":
        return _row_stackcreate(row)
    if group == "prefs":
        props = {}
        new_image.save_preferences(props)
        keys = (new_image.TYPE_KEY, new_image.FILL_KEY, new_image.WIDTH_KEY,
                new_image.HEIGHT_KEY, new_image.SLICES_KEY)
        return {"outcome": "OK", "answer": " ".join(f"{k}={props[k]}" for k in keys),
                "log": "-", "error": "-"}
    if group == "oom":
        return {"outcome": "REFUSED", "answer": OOM_REFUSAL}
    if row["outcome"] == "POINTER":
        # A row the reference wrote to say where a group went, not to record an answer. Passed
        # through rather than skipped silently, so the count still adds up.
        return {"outcome": "POINTER", "answer": row["answer"], "log": "-", "error": "-"}
    if group == "mem" and row["note"] == "overflows" and not _overflows_here(row):
        # **`NO SPECIMEN`, printed rather than omitted** (`CONTEXT.md`'s twenty-eighth
        # caution). These rows exist to make the memory check *fire*, and whether it fires
        # here depends on `IJ.max_memory`, which is this desktop's physical RAM. If a machine
        # ever has more than the request, the row stops being a test and says so instead of
        # passing.
        return {"outcome": "NO SPECIMEN", "answer": _no_specimen_reason(row)}
    door = GROUP_DOORS.get(group)
    if door is None:
        return {"outcome": "NOT RUN"}
    _reset_world()
    _seed(row)
    try:
        with _allocation_budget():
            imp = door(row)
    except NotTranscribed as exc:
        return {"outcome": "REFUSED", "answer": str(exc)}
    except BudgetExceeded as exc:
        return {"outcome": "OVER BUDGET", "answer": str(exc), **_log_cells()}
    except (AttributeError, ValueError, IndexError, MemoryError) as exc:
        return {"outcome": "THREW", "answer": f"{type(exc).__name__}: {exc}",
                **_log_cells()}
    cells = image_cells(imp)
    cells.update(_log_cells())
    return cells


class BudgetExceeded(Exception):
    """A row whose request should have been refused started allocating instead."""


#: What **any** row may allocate in total before the budget stops it. Every row that reaches a
#: door allocates kilobytes: the largest shape in the whole reference that is not refused first
#: is 4x3x3. The two groups that ask for gigabytes never run — `oom` returns `REFUSED` by name
#: and the `mem` overflows are refused by the code under test — so 64 MiB is four orders of
#: magnitude of headroom, and there is deliberately **no** size trigger to get wrong: sizing a
#: row means reading its `bd`, and the `odd` group's whole point is a `bd` of 0 that `NewImage`
#: cannot size. A guard that has to parse the row before it can protect the machine is a guard
#: with a hole in it.
BUDGET_BYTES = 64 << 20


@contextlib.contextmanager
def _allocation_budget():
    """Cap what one row may allocate, and **say so** if the cap is hit.

    THE CRASH THIS EXISTS TO PREVENT
    ================================

    The `mem` group's failing shape is 1000x1000x1000000 — 931 GiB — and it is that shape
    because it has to be: the request must exceed both ij1's `-Xmx` heap and `IJ.max_memory`'s
    physical-RAM ceiling, and ij1 allocates slice 1 *before* the check, so the plane must stay
    inside a signed int while the total does not. A million small slices is the only shape that
    satisfies both.

    Which makes it the worst possible shape to run with the memory check broken. Every
    individual `np.zeros((1000, 1000))` succeeds, so **nothing raises** — the loop simply keeps
    going, a megabyte at a time, until the machine is gone. #93's mutation pass disarmed that
    check (`the memory check never runs`) and scored it against the suite: it took the desktop
    down twice, once from `pytest` and once from `--compare`, because a killed run had left the
    mutation live on disk.

    WHY THE BUDGET AND NOT A SAFER SHAPE
    ====================================

    There is no safer shape. A request that fails in **one** allocation would raise `MemoryError`
    instantly and need no budget — but it requires a plane larger than `Integer.MAX_VALUE`
    bytes, which ij1 cannot allocate at all, so the row would stop measuring the check and start
    measuring `NegativeArraySizeException`. Any shape that reaches 931 GiB by *accumulation*
    thrashes when the guard goes. So the hazard is inherent to the specimen, and the guard has
    to be here, in the harness that drives it.

    WHY IT IS A MEASUREMENT AND NOT A MASK
    ======================================

    Real PyFiji refuses these rows without allocating past slice 1, so the budget is unreachable
    on any correct build and cannot hide an answer. When it *is* reached, that is itself the
    finding, and it is reported as `OVER BUDGET` — a row that disagrees, loudly, rather than a
    row that silently passes. `CONTEXT.md`'s twenty-eighth caution, applied to a hazard instead
    of a gap.

    And it covers `tests/test_new_image.py` for free, because the tests reach these rows through
    this same function. One guard, both doors.

    **The patch is process-global while it is held**, because it replaces `np.zeros` on the
    module rather than on a caller — the only interception point that reaches
    `create_stack`'s loop without threading a parameter through five creators. Safe here: this
    survey is single-threaded (its one use of `threading` renames the current thread for
    `Macro.getOptions`) and pytest drives rows on the main thread. A future caller that ran rows
    concurrently would need this scoped per thread, and that is the sentence saying so.
    """
    spent = [0]
    real = np.zeros

    def counted(shape, *args, **kwargs):
        out = real(shape, *args, **kwargs)
        spent[0] += out.nbytes
        if spent[0] > BUDGET_BYTES:
            raise BudgetExceeded(
                f"OVER BUDGET: {spent[0]} bytes allocated on one row before the budget "
                f"({BUDGET_BYTES}) stopped it — a row that should have been refused is "
                "allocating instead. The memory check at NewImage.java:50-70 is not firing; "
                "see tools/new_image_survey.py._allocation_budget.")
        return out

    np.zeros = counted
    try:
        yield
    finally:
        np.zeros = real


def _request_bytes(row) -> int:
    """`createStack`'s own `size`, `NewImage.java:43-46` — the request the check weighs."""
    per = {8: 1, 16: 2, 32: 4, 24: 4}[int(row["bd"])]
    return int(row["w"]) * int(row["h"]) * int(row["slices"]) * per


def _overflows_here(row) -> bool:
    """Whether the memory check can fire on *this* machine for this row.

    The reference's failing shape is 1000x1000x1000000 — 931 GiB — chosen to exceed both ij1's
    `-Xmx` heap and `IJ.max_memory`'s physical-RAM ceiling. This is the guard that says so out
    loud rather than assuming it, because the second ceiling is the desktop's.
    """
    ceiling = ij_module.max_memory()
    return ceiling > 0 and _request_bytes(row) > ceiling


def _no_specimen_reason(row) -> str:
    return (f"NO SPECIMEN: the row asks for {_request_bytes(row)} bytes and "
            f"IJ.max_memory() reports {ij_module.max_memory()} — the check cannot fire here, "
            "so the row measures the desktop rather than NewImage.java:50-70. Enlarge the "
            "reference's failing shape (tools/new_image_reference.js, the `mem` group).")


def _row_stackcreate(row):
    """`ImageStack.create` answers a `Stack` and not an `ImagePlus`, so its cells are its own."""
    stack = image_stack.create(int(row["w"]), int(row["h"]), int(row["slices"]),
                               int(row["bd"]))
    volume = np.stack(stack.slices) if stack.slices else np.zeros((0, 0, 0))
    cells = {
        "outcome": "OK",
        "bits": str(stack.bit_depth),
        "size": f"{stack.width}x{stack.height}",
        "stacksize": str(stack.size()),
        "range": f"{_js(stack.dmin)}/{_js(stack.dmax)}",
        "signedint": "true" if stack.signed_int else "false",
        "labels": "|".join("~" if lb is None else str(lb) for lb in stack.labels),
        "log": "-", "error": "-",
    }
    cells.update(_stack_cells(volume, stack.image_type))
    return cells


def _row_bpnoise(row):
    """`ByteProcessor.noise` on a **pre-filled** plane — the rejection loop's own bounds.

    `NewImage`'s byte fill offsets a zeroed plane to 127 and draws at sd 31, which is four sigma
    from either end, so `v>=0 && v<=255` almost never rejects and two mutants of the loop
    survived 420 rows of the `create` group. These rows are the same method with a specimen that
    reaches the branch: 255 at sd 90 rejects hard at the top, 0 at sd 90 at the bottom, and
    **255 at sd 1** is the one that separates `<=255` from `<255`.
    """
    fill, sd = (int(part.split("=")[1]) for part in row["arg"].split(" "))
    zeros = np.zeros((int(row["h"]), int(row["w"])), dtype=np.uint8)
    plane = byte_processor.add(zeros, fill)
    image_processor.set_random_seed(float(row["seed"]))
    out = byte_processor.noise(plane, sd)
    return {"outcome": "OK",
            "firstrow": ",".join(str(int(v)) for v in out.reshape(-1)),
            "out_md5": _md5(out.tobytes()),
            "log": "-", "error": "-"}


def _bits(x: float) -> str:
    """A double's raw IEEE bits as lowercase hex, matching `Long.toHexString`."""
    return format(struct.unpack("<Q", struct.pack("<d", float(x)))[0], "x")


def _row_random(row):
    """The `random` group: `java.util.Random`'s three streams, as raw bit patterns.

    `firstrow` is twelve `nextDouble`, `out_md5` twelve `nextGaussian`, `answer` twelve
    `nextInt` — the reference reuses three columns rather than adding three, which is why this
    handler exists instead of a shared one.
    """
    seed = int(row["seed"])
    if row["door"] == "setSeed clears the pair":
        one = java_random.Random()
        one.set_seed(seed)
        first = _bits(one.next_gaussian())
        one.set_seed(seed)
        reseeded = _bits(one.next_gaussian())
        two = java_random.Random()
        two.set_seed(seed)
        two.next_gaussian()
        partner = _bits(two.next_gaussian())
        return {"outcome": "OK", "firstrow": first, "out_md5": reseeded,
                "answer": partner, "log": "-", "error": "-"}
    doubles = java_random.Random()
    doubles.set_seed(seed)
    gaussians = java_random.Random()
    gaussians.set_seed(seed)
    ints = java_random.Random()
    ints.set_seed(seed)
    return {
        "outcome": "OK",
        "firstrow": ",".join(_bits(doubles.next_double()) for _ in range(12)),
        "out_md5": ",".join(_bits(gaussians.next_gaussian()) for _ in range(12)),
        "answer": ",".join(str(ints.next_int()) for _ in range(12)),
        "log": "-", "error": "-",
    }


# ---------------------------------------------------------------------------
# The dialog table.
# ---------------------------------------------------------------------------

DIALOG_RESULT = ("answer", "gwidth", "gheight", "gslices", "gtype", "gfill",
                 "name", "staticWidth", "staticHeight", "staticSlices",
                 "staticType", "staticFillWith", "log", "error")


def dialog_row(row: dict[str, str]) -> dict[str, str]:
    """One `showDialog` row, driven through macro options exactly as the reference drove it.

    **The thread has to be named `Run$_…`** for `Macro.getOptions()` to answer — the same
    precondition the reference's header describes, and `macro.get_options` reproduces the name
    test because it is a real ij1 gate rather than an artefact of `jjs`.
    """
    if row["group"] in ("prefs", "unreachable"):
        return _dialog_special(row)
    if row["presetType"] != "-":
        new_image.STATICS["type"] = int(row["presetType"])
    if row["presetFill"] != "-":
        new_image.STATICS["fill"] = int(row["presetFill"])
    _reset_world()
    macro.set_options(row["options"])
    instance = new_image.NewImage()
    try:
        answer = "true" if instance.show_dialog() else "false"
    except IndexError as exc:
        # ij1's `ArrayIndexOutOfBoundsException: 4` at `:410` — the fill clamp targeting
        # `FILL_WHITE` on a four-entry list. The reference's cell carries Java's class name and
        # its frame, so only the *fact* is compared; `KNOWN_DIVERGENCES` is not needed because
        # `THREW`-shaped answers are matched by prefix below.
        answer = f"THREW {type(exc).__name__}: {exc}"
    finally:
        macro.set_options(None)
    cells = {
        "answer": answer,
        "gwidth": str(instance.gwidth), "gheight": str(instance.gheight),
        "gslices": str(instance.gslices), "gtype": str(instance.gtype),
        "gfill": str(instance.gfill),
        "name": str(new_image.STATICS["name"]),
        "staticWidth": str(new_image.STATICS["width"]),
        "staticHeight": str(new_image.STATICS["height"]),
        "staticSlices": str(new_image.STATICS["slices"]),
        "staticType": str(new_image.STATICS["type"]),
        "staticFillWith": str(new_image.STATICS["fill"]),
    }
    cells.update(_log_cells())
    return cells


def _dialog_special(row):
    if row["group"] == "prefs":
        props = {}
        new_image.save_preferences(props)
        keys = (new_image.TYPE_KEY, new_image.FILL_KEY, new_image.WIDTH_KEY,
                new_image.HEIGHT_KEY, new_image.SLICES_KEY)
        return {"answer": " ".join(f"{k}={props[k]}" for k in keys),
                "log": "-", "error": "-"}
    # The `unreachable` row is the reference saying what its own instrument cannot reach —
    # `wasCanceled()` under macro options. PyFiji answers the same string, because agreeing
    # about an absence is the only honest thing to do with it, and `test_new_image.py` drives
    # the cancel arm directly.
    return {"answer": "NO INSTRUMENT", "log": "-", "error": "-"}


def compare() -> int:
    threading.current_thread().name = "Run$_new_image_survey"
    total_cells = 0
    bad: list[tuple[dict, dict, list[str], str]] = []
    declared: list[tuple[dict, str, str]] = []
    refused: collections.Counter[str] = collections.Counter()
    rows = read_rows(REFERENCE) + read_rows(OOM)

    for r in rows:
        got = pyfiji_row(r)
        if got["outcome"] in ("REFUSED", "NOT RUN", "NO SPECIMEN", "POINTER"):
            refused[f'{got["outcome"]}: {r["group"]}/{r["door"]}/{r["fill"]}'] += 1
            continue
        columns = (THREW_COLUMNS if "THREW" in (r["outcome"], got["outcome"])
                   else RESULT_COLUMNS)
        if r["outcome"] != "OK" or got["outcome"] != "OK" or group_has_no_image(r):
            # **`title` is diffed only where it is a *reading*.** On a row that produced no
            # image — a throw, a null, or a group whose door answers a `Stack` rather than an
            # `ImagePlus` — the reference's cell is the recipe echoing itself, and comparing it
            # would be joining on the input a second time. See `INPUT_COLUMNS`: it is both, and
            # which one it is depends on whether there was something to ask.
            columns = tuple(c for c in columns if c != "title")
        columns = tuple(c for c in columns if r.get(c, "-") != "-" or c in got)
        diff = [c for c in columns if str(r[c]) != str(got.get(c, "-"))]
        total_cells += len(columns)
        for c in list(diff):
            key = (r["group"], r["note"], c)
            if key in KNOWN_DIVERGENCES:
                declared.append((r, c, KNOWN_DIVERGENCES[key]))
                diff.remove(c)
        if diff:
            bad.append((r, got, diff, "reference"))

    dialog_rows = read_rows(DIALOG)
    saved = dict(new_image.STATICS)
    for r in dialog_rows:
        got = dialog_row(r)
        cols = tuple(c for c in DIALOG_RESULT if c in got)
        # A `THREW` answer is compared as *"both threw"* and not on the exception's wording,
        # which is Java's — the same rule `THREW_COLUMNS` applies to the reference table.
        diff = []
        for c in cols:
            want, have = str(r[c]), str(got[c])
            if c == "answer" and want.startswith("THREW") and have.startswith("THREW"):
                continue
            if want != have:
                diff.append(c)
        total_cells += len(cols)
        if diff:
            bad.append((r, got, diff, "dialog"))
    new_image.STATICS.update(saved)

    n = len(rows) + len(dialog_rows)
    ok = n - sum(refused.values()) - len(bad)
    print(f"{n} reference rows, {total_cells} cells: {ok} rows agree, "
          f"{len(bad)} disagree, {len(declared)} cells diverge by decision, "
          f"{sum(refused.values())} refused by name")
    for reason, count in refused.most_common():
        print(f"    {count:4d}  {reason}")
    seen = set()
    for r, c, why in declared:
        key = (r["group"], r["note"], c)
        if key in seen:
            continue
        seen.add(key)
        print(f'  DECLARED  {r["group"]}/{r["note"]} {c}: {why}')
    for r, got, diff, table in bad[:25]:
        where = " ".join(f"{c}={r[c]!r}->{got.get(c)!r}" for c in diff)
        print(f'  {table:9s} {r.get("group", "-"):10s} {r.get("door", "-"):20s} '
              f'bd={r.get("bd", "-")} fill={r.get("fill", "-")} '
              f'{r.get("w", "-")}x{r.get("h", "-")}x{r.get("slices", "-")}  {where[:360]}')
    if len(bad) > 25:
        print(f"  ... and {len(bad) - 25} more")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--compare", action="store_true",
                    help="diff PyFiji against the three committed reference tables")
    args = ap.parse_args(argv)
    if args.compare:
        return compare()
    ap.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
