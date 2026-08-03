"""PyFiji's own `Image ▸ Duplicate...`, against ij1's 545 measured rows.

    python tools/duplicator_survey.py --write-synth     # print the recipe, for the JS side
    python tools/duplicator_survey.py --compare         # every cell, both tables

`docs/wayfinder/duplicator-reference.tsv` (525 rows, twelve windowless groups) and
`docs/wayfinder/duplicator-interactive.tsv` (20 rows, the modal door) are
`tools/duplicator_reference.js`'s output. This module builds the **same specimens** through
PyFiji's own classes and diffs every cell. `tests/test_duplicator.py` is the assertion; this
is the tool that says which cell moved.

**The specimen recipe is written twice on purpose** ([#87](https://github.com/aseeber/PyFiji/issues/87)):
the input is part of what is under test, so opening a file would launder it. `in_md5` joins
the two sides and `--write-synth` prints the recipe so a divergence in the *builder* is
visible before any comparison runs.

WHAT IS COMPARED AND WHAT IS ONLY RECORDED
=========================================
#92's rule — **recipe against reading, not input against output**. `in_md5` and `indims` are
things this harness *constructs*, so they are join keys. `inrange` and `inroi` are things it
*asks the subject for*, so they are diffed:

* `inrange` because an 8-bit image answers a hard-coded 0..255 while 16- and 32-bit derive
  theirs from the current slice's pixels, and both stack doors read exactly that;
* `inroi` because `Roi(x,y,w,h)` **clamps width and height up to 1** in ij1's constructor
  (`Roi.java:148-149`) and `Line`/`PolygonRoi` compute their own bounds, while PyFiji has one
  `Roi` dataclass with no constructor arithmetic — so without this column the two sides would
  build different selections and every downstream cell would disagree for a reason no column
  named.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from pyfiji.ij1 import (calibration as cal_mod, color_processor, composite_image,  # noqa: E402
                        duplicator, generic_dialog, image_plus, image_processor,
                        image_stack, macro, overlay as overlay_mod)
from pyfiji.ij1.calibration import Calibration, STRAIGHT_LINE  # noqa: E402
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import (COLOR_256, COLOR_RGB, GRAY8, GRAY16,  # noqa: E402
                                   GRAY32, ImagePlus, java_double_string)
from pyfiji.ij1.lut import Lut  # noqa: E402
from pyfiji.ij1.roi import COMPOSITE, LINE, OVAL, POLYGON, RECTANGLE, Roi  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REFERENCE = os.path.join(REPO, "docs", "wayfinder", "duplicator-reference.tsv")
INTERACTIVE = os.path.join(REPO, "docs", "wayfinder", "duplicator-interactive.tsv")
#: What the reference run's environment *was*, one table per launch. Not compared — nothing on
#: this side has an environment to compare it against — but asserted by
#: `tests/test_duplicator.py`, because `ij.recording false` and `prefs.loaded false` are the
#: claims that make four of `duplicator.py`'s named absences unreachable rather than merely
#: unwritten. #89's rule: a run that never acquired an ambient value has to *say* so.
ENV = os.path.join(REPO, "docs", "wayfinder", "duplicator-env.tsv")
INTERACTIVE_ENV = os.path.join(REPO, "docs", "wayfinder",
                               "duplicator-interactive-env.tsv")

#: The join keys — what the harness *builds*. Everything else in a row is an answer.
INPUT_COLUMNS = ("group", "door", "specimen", "roi", "arg", "in_md5", "intype", "indims")
#: Read from the subject on the way in, so diffed. See the module docstring. `inpal` earns its
#: place twice over: `run(imp)` builds its output stack out of the input's front colour model
#: (`:258`), so without it a `palette` disagreement has two possible homes — and it is what
#: localised #94's composite disagreement to `ImagePlus.color_model`'s COLOR arm rather than to
#: anything `Duplicator` does.
PRE_COLUMNS = ("inrange", "inroi", "inpal")
#: Every cell diffed on an image-door row. **`abort`, `log` and `error` are in the list**, and
#: they were not until `tests/test_duplicator.py`'s shape test asked why the reference carried
#: three columns nothing compared — 1635 cells, three of them non-default. All three are
#: ambient state rather than properties of the output, which is exactly why they were easy to
#: measure and forget to read:
#:
#: * `abort` is `Macro.abort`, and it is `true` on the three Cancel rows because
#:   `GenericDialog.wasCanceled()` is a getter with a side effect (`:1175-1180`);
#: * `log` is `-` on all 545 rows, which is #91's rule holding rather than an absence: `IJ.log`
#:   writes **nowhere** when `logPanel==null && ij==null` (`IJ.java:554-561`), and the JS reads
#:   the other end of a peerless `TextPanel` to prove it;
#: * `error` is `-` on all 545, because `duplicateHyperstack`'s `IJ.error` at `:575` needs a
#:   zero-size output from a selection `:64-65` has already deleted.
RESULT_COLUMNS = ("outcome", "title", "type", "bits", "size", "dims", "stacksize",
                  "hyper", "openhyper", "composite", "mode", "luts", "range", "palette",
                  "calfunc", "calcoeff", "calunit", "calorigin",
                  "out_md5", "slices", "labels", "props", "info",
                  "outroi", "srcroi", "overlay", "position", "changes",
                  "statics", "abort", "log", "error", "answer")
#: A row that threw carries nothing else worth diffing but the exception — and the ambient
#: three, because a throw is exactly where a stray abort would hide.
THREW_COLUMNS = ("outcome", "abort", "log", "error", "answer")

#: Every cell PyFiji answers differently **by a decision**, keyed by
#: `(group, door, specimen, column)` and printed by `--compare`. Asserted by key, by size and
#: by reason in `tests/test_duplicator.py`, so one cannot appear silently or quietly stop
#: diverging.
#:
#: **Empty, and that is a result rather than an omission.** It held one entry — that
#: `ByteProcessor.crop` carries the display range on `baseCM!=null` where `Plane` tests
#: `dmin is not None` — and the entry was wrong about being observable: `setMinAndMax` is what
#: sets `baseCM` (`ByteProcessor.java:441`), so the two conditions coincide on every input the
#: harness can build, and the `procrop` group's own setup line calls it. The rule still holds
#: and lives where the code is (`image_processor.Plane.create_processor`). The dict stays so
#: that a future divergence has a home and `--compare` keeps reporting the count.
KNOWN_DIVERGENCES: dict[tuple[str, str, str, str], str] = {}

#: Rows where **ij1** has no answer, keyed by the marker its `answer` cell carries. The
#: instrument failed, not the subject, so there is nothing for PyFiji to agree with — the
#: row is counted and named rather than compared. One entry, and finding it was the point of
#: the marker: without it the row read as `outcome=NULL`, indistinguishable from a command
#: that returned null.
NO_REFERENCE_ANSWER = {
    "WORKERSTUCK":
        "the reference's worker was still in a modal `setVisible(true)` after 8 s. "
        "`Macro.setOptions(\"\")` **removes** the table entry (Macro.java:99-100), so the "
        "empty-options case is the interactive door wearing the macro door's clothes: "
        "`GenericDialog` latches `macro=false` and shows a real dialog. The `intr` group is "
        "where that door is measured, with a dismissal mechanism that does not need a peer",
}

#: Rows PyFiji declines to answer, with the reason. **Not a gap**: each is a refusal this
#: ticket decided on, and `--compare` prints the count and the reason per class.
NOT_ANSWERABLE = {
    "UnclippableRoi":
        "ShapeRoi.and through java.awt.geom.Area (Duplicator.java:684-687) — a "
        "non-rectangular selection that hangs off the edge. ij1's answer for `poly` is "
        "bounds (-1,1,8,7), which is not the arithmetic intersection of anything",
}


# ---------------------------------------------------------------------------
# the specimens — the same recipe as tools/duplicator_reference.js's SPECIMENS
# ---------------------------------------------------------------------------
def _dcm_short():
    """`dcmShort` — has a newline past index 0 and `0002,`, and is 45 characters."""
    return "0002,0000 Group Length: 190\n0002,0001 Version\n"


def _dcm_no_newline():
    """`dcmNoNewline` — over 250 with `0002,`, and no newline anywhere."""
    s = "0002,0000 Group Length: 190 "
    while len(s) < 300:
        s += "0008,0018 SOP Instance UID: 1.2.840.113619 "
    return s


def _dcm_untagged():
    """`dcmUntagged` — over 250 with a newline, and no `0002,`."""
    s = "0008,0018 SOP Instance UID\n0008,0020 Study Date\n"
    while len(s) < 300:
        s += "0008,0018 SOP Instance UID: 1.2.840.113619\n"
    return s


def _dcm_leading_newline():
    r"""`dcmLeadingNewline` — all three conditions, with the newline at index **0**, which
    `label.find("\n") > 0` reads as *not multi-line*.

    A raw docstring, because an unescaped `\n` in it would be a newline rather than the two
    characters the rule is about — which is this specimen's own subject, one level up."""
    return "\n" + _dicom_label()


def _dicom_label():
    s = ("0002,0000 Group Length: 190\n"
         "0002,0001 File Meta Information Version\n")
    while len(s) < 300:
        s += "0008,0018 SOP Instance UID: 1.2.840.113619\n"
    return s


def _colour_palette():
    """The JS `colourModel()`, as a 256x3 `uint8` table. `(i*7)&255` in Nashorn narrows the
    way a Java `(byte)` cast does, which is what `uint8` holds here — an explicit `- 128`
    would be a *different palette*, which #92's `palette` column caught."""
    i = np.arange(256, dtype=np.uint32)
    return np.stack([((i * 7) & 255).astype(np.uint8),
                     ((i * 61) & 255).astype(np.uint8),
                     ((i * 151) & 255).astype(np.uint8)], axis=1)


#: A fill is `(z0, z1, y0, y1, x0, x1, value)` over the half-open box, applied in order.
#: `("bits", n)` is a float32 **bit pattern**, the only way to put a chosen NaN payload in a
#: specimen and have both languages agree.
SPECIMENS = {
    "g8": dict(bits=8, d=1, h=9, w=12, title="plain8", fills=[
        (0, 1, 0, 9, 0, 12, 30), (0, 1, 0, 9, 8, 12, 200), (0, 1, 2, 4, 3, 6, 255),
        (0, 1, 7, 9, 0, 2, 0)]),
    "g8lut": dict(bits=8, d=1, h=9, w=12, title="inverted8", lut="invert", range=(20, 100),
                  fills=[(0, 1, 0, 9, 0, 12, 30), (0, 1, 0, 9, 8, 12, 200),
                         (0, 1, 2, 4, 3, 6, 255)]),
    "g8cal": dict(bits=8, d=1, h=9, w=12, title="cal8",
                  cal=dict(func=0, coeff=(100.0, 0.5), unit="OD", origin=(3.5, 2.0),
                           pixel=(0.25, 0.5), unit_name="micron"),
                  fills=[(0, 1, 0, 9, 0, 12, 30), (0, 1, 0, 9, 8, 12, 200),
                         (0, 1, 2, 4, 3, 6, 255)]),
    "g8p": dict(bits=8, d=1, h=9, w=12, title="props8",
                props=(("Foo", "bar"), ("Baz", "qux")), info="hello\ninfo",
                fills=[(0, 1, 0, 9, 0, 12, 30), (0, 1, 2, 4, 3, 6, 255)]),
    "c256": dict(bits=8, d=1, h=9, w=12, title="indexed8", lut="color", color256=True,
                 fills=[(0, 1, 0, 9, 0, 12, 30), (0, 1, 0, 9, 8, 12, 200),
                        (0, 1, 2, 4, 3, 6, 255)]),
    "g16": dict(bits=16, d=1, h=9, w=12, title="plain16", fills=[
        (0, 1, 0, 9, 0, 12, 1000), (0, 1, 0, 9, 8, 12, 40000),
        (0, 1, 2, 4, 3, 6, 65535), (0, 1, 7, 9, 0, 2, 0)]),
    "g16s": dict(bits=16, d=1, h=9, w=12, title="signed16", cal=dict(signed=True),
                 fills=[(0, 1, 0, 9, 0, 12, 32768), (0, 1, 0, 9, 8, 12, 40000),
                        (0, 1, 2, 4, 3, 6, 65535)]),
    "g32": dict(bits=32, d=1, h=9, w=12, title="float32", fills=[
        (0, 1, 0, 9, 0, 12, 1.5), (0, 1, 0, 9, 8, 12, -12.25),
        (0, 1, 2, 4, 3, 6, ("bits", 0x7FC0DEAD))]),
    "rgb": dict(bits=24, d=1, h=9, w=12, title="colour", fills=[
        (0, 1, 0, 9, 0, 12, 0x0A14C8), (0, 1, 0, 9, 8, 12, 0xFF8040),
        (0, 1, 2, 4, 3, 6, 0x00FFFFFF), (0, 1, 7, 9, 0, 2, 0)]),
    "st8": dict(bits=8, d=4, h=9, w=12, title="stack8", slice=2,
                labels=("one", "two", "three", "four"), fills=[
        (0, 4, 0, 9, 0, 12, 20), (0, 1, 0, 9, 0, 6, 5), (1, 2, 0, 9, 0, 6, 77),
        (2, 3, 0, 9, 0, 12, 255), (3, 4, 2, 4, 3, 6, 128)]),
    "st16": dict(bits=16, d=3, h=9, w=12, title="stack16", slice=2, range=(500, 3000),
                 labels=("a", "b", "c"), fills=[
        (0, 3, 0, 9, 0, 12, 1000), (0, 1, 0, 9, 0, 6, 40000),
        (1, 2, 0, 9, 0, 6, 7000), (2, 3, 0, 9, 0, 12, 65535)]),
    "strgb": dict(bits=24, d=3, h=9, w=12, title="stack rgb", slice=2,
                  labels=("a", "b", "c"), fills=[
        (0, 3, 0, 9, 0, 12, 0x0A14C8), (0, 1, 0, 9, 0, 6, 0xFF8040),
        (1, 2, 0, 9, 0, 6, 0x123456), (2, 3, 0, 9, 0, 12, 0x00FFFFFF)]),
    "tser": dict(bits=8, d=4, h=9, w=12, title="tseries8", dims=(1, 1, 4), slice=2,
                 labels=("t1", "t2", "t3", "t4"), fills=[
        (0, 4, 0, 9, 0, 12, 20), (0, 1, 0, 9, 0, 6, 5), (1, 2, 0, 9, 0, 6, 77),
        (3, 4, 0, 9, 0, 12, 250)]),
    "hyp8": dict(bits=8, d=6, h=9, w=12, title="hyper8", dims=(1, 3, 2), slice=3,
                 labels=("z1t1", "z2t1", "z3t1", "z1t2", "z2t2", "z3t2"), fills=[
        (0, 6, 0, 9, 0, 12, 100), (0, 1, 0, 9, 0, 6, 1), (2, 3, 0, 9, 0, 6, 44),
        (5, 6, 0, 9, 0, 12, 200)]),
    "cmp8": dict(bits=8, d=4, h=9, w=12, title="composite8", dims=(2, 2, 1), slice=3,
                 composite="COLOR", lut1="cyan", fills=[
        (0, 4, 0, 9, 0, 12, 150), (0, 1, 0, 9, 0, 6, 151), (1, 2, 0, 9, 0, 6, 40),
        (2, 3, 0, 9, 0, 6, 90), (3, 4, 0, 9, 0, 12, 159)]),
    "cmpgs": dict(bits=8, d=4, h=9, w=12, title="composite8 grey", dims=(2, 2, 1), slice=3,
                  composite="GRAYSCALE", lut1="cyan", fills=[
        (0, 4, 0, 9, 0, 12, 150), (0, 1, 0, 9, 0, 6, 151), (1, 2, 0, 9, 0, 6, 40),
        (2, 3, 0, 9, 0, 6, 90), (3, 4, 0, 9, 0, 12, 159)]),
    "cmp1": dict(bits=8, d=3, h=9, w=12, title="composite1", dims=(3, 1, 1), slice=2,
                 composite="COMPOSITE", lut1="cyan", fills=[
        (0, 3, 0, 9, 0, 12, 150), (0, 1, 0, 9, 0, 6, 151), (1, 2, 0, 9, 0, 6, 40),
        (2, 3, 0, 9, 0, 12, 159)]),
    "stdcm": dict(bits=8, d=2, h=9, w=12, title="dicomish", slice=1, dicom_label=True,
                  fills=[(0, 2, 0, 9, 0, 12, 20), (0, 1, 0, 9, 0, 6, 5),
                         (1, 2, 0, 9, 0, 12, 240)]),
    # -- what the mutation pass earned (#94) -------------------------------------
    # Four labels, each one condition short of `crop`'s DICOM test (`:315`), so each shows
    # that one of its three conjuncts is load-bearing; `stdcm` above satisfies all three.
    "dcmshort": dict(bits=8, d=2, h=9, w=12, title="dcm short", slice=1,
                     labels=(_dcm_short(), "two"), fills=[(0, 2, 0, 9, 0, 12, 20)]),
    "dcmnonl": dict(bits=8, d=2, h=9, w=12, title="dcm one line", slice=1,
                    labels=(_dcm_no_newline(), "two"), fills=[(0, 2, 0, 9, 0, 12, 21)]),
    "dcmuntag": dict(bits=8, d=2, h=9, w=12, title="dcm untagged", slice=1,
                     labels=(_dcm_untagged(), "two"), fills=[(0, 2, 0, 9, 0, 12, 22)]),
    "dcmlead": dict(bits=8, d=2, h=9, w=12, title="dcm leading nl", slice=1,
                    labels=(_dcm_leading_newline(), "two"), fills=[(0, 2, 0, 9, 0, 12, 23)]),
    # A single plane carrying a `Slice_Label` **property** — `crop`'s `else` at `:327-331`.
    "g8sl": dict(bits=8, d=1, h=9, w=12, title="labelled8", slice=1,
                 props=(("Slice_Label", "solo"),), fills=[(0, 1, 0, 9, 0, 12, 24)]),
    # An empty label on the current slice — `getNewTitle`'s `:544-545`, which turns it back
    # into *no label* so the title falls back to the image's name.
    "stempty": dict(bits=8, d=2, h=9, w=12, title="emptylabel", slice=1,
                    labels=("", "two"), fills=[(0, 2, 0, 9, 0, 12, 25)]),
    # Two channels, two slices, COMPOSITE mode: the one shape whose `singleComposite` is
    # false while it is a multi-channel COMPOSITE composite (`:562-567`).
    "cmp2": dict(bits=8, d=4, h=9, w=12, title="composite2", dims=(2, 2, 1), slice=3,
                 composite="COMPOSITE", lut1="cyan", fills=[
        (0, 4, 0, 9, 0, 12, 150), (0, 1, 0, 9, 0, 6, 151), (1, 2, 0, 9, 0, 6, 40),
        (2, 3, 0, 9, 0, 6, 90), (3, 4, 0, 9, 0, 12, 159)]),
    # A calibrated hyperstack, so `run(imp,c..t)`'s `:454-456` origin shift has a non-zero
    # origin to shift — `g8cal` is a single plane and never reached that door.
    "hypcal": dict(bits=8, d=6, h=9, w=12, title="hyper cal", dims=(1, 3, 2), slice=3,
                   cal=dict(func=0, coeff=(100.0, 0.5), unit="OD", origin=(3.5, 2.0),
                            pixel=(0.25, 0.5), unit_name="micron"),
                   labels=("z1t1", "z2t1", "z3t1", "z1t2", "z2t2", "z3t2"),
                   fills=[(0, 6, 0, 9, 0, 12, 100), (2, 3, 0, 9, 0, 6, 44)]),
}

_TYPE_FOR_BITS = {8: GRAY8, 16: GRAY16, 24: COLOR_RGB, 32: GRAY32}
_DTYPE_FOR_BITS = {8: np.uint8, 16: np.uint16, 24: np.uint32, 32: np.float32}

#: **Built from explicit bounds**, because PyFiji has no `Roi` subclass with a constructor of
#: its own — see the module docstring on `inroi`. The numbers are ij1's, as its constructors
#: produced them, and `inroi` is the cell that proves it.
ROIS = {
    "-": None,
    "rin": lambda: Roi(2, 1, 6, 5, type=RECTANGLE),
    "rpart": lambda: Roi(-3, -2, 6, 5, type=RECTANGLE),
    "rout": lambda: Roi(100, 100, 5, 5, type=RECTANGLE),
    "oval": lambda: Roi(2, 1, 6, 5, type=OVAL),
    "poly": lambda: Roi(-2, 1, 10, 6, type=POLYGON, xs=(-2, 8, 5), ys=(1, 2, 7)),
    "line": lambda: Roi(1, 1, 8, 6, type=LINE),
    # ij1's `Roi(5,5,0,0)` is a **1×1** selection; see `duplicator.crop_roi`.
    "zero": lambda: Roi(5, 5, 1, 1, type=RECTANGLE),
    "hline": lambda: Roi(1, 1, 8, 1, type=LINE),
    "flatpoly": lambda: Roi(1, 3, 7, 0, type=POLYGON, xs=(1, 8, 4), ys=(3, 3, 3)),
    # -- the three boundary selections the mutation pass earned (#94) -------------
    # `rfull` sits exactly on `cropRoi`'s clip test (`:684`, `bx+bw > w` false by one),
    # `redge` on `run(String)`'s `x >= width` (`:51`) and `rneg` on its `x+width <= 0`.
    "rfull": lambda: Roi(0, 0, 12, 9, type=RECTANGLE),
    "redge": lambda: Roi(12, 1, 5, 5, type=RECTANGLE),
    "rneg": lambda: Roi(-5, 1, 5, 5, type=RECTANGLE),
}


def _fill_value(v, bits):
    if isinstance(v, tuple):
        return float(np.frombuffer(np.uint32(v[1]).tobytes(), dtype=np.float32)[0])
    if bits == 24:
        return np.uint32(v)
    return v


def make_stack(name):
    """`makeStack` — `ImageStack.create` then `setVoxel` per fill, #88's rule."""
    s = SPECIMENS[name]
    st = image_stack.create(s["w"], s["h"], s["d"], s["bits"])
    for f in s["fills"]:
        v = _fill_value(f[6], s["bits"])
        for z in range(f[0], f[1]):
            for y in range(f[2], f[3]):
                for x in range(f[4], f[5]):
                    st.set_voxel(x, y, z, v)
    for i, label in enumerate(s.get("labels", ())):
        st.set_slice_label(label, i + 1)
    if s.get("dicom_label"):
        for i in range(s["d"]):
            st.set_slice_label(_dicom_label(), i + 1)
    return st


def make_image(name):
    """`makeImage` — **the same order as the JS**, which is fixed because several steps read
    what an earlier one wrote."""
    s = SPECIMENS[name]
    st = make_stack(name)
    imp = image_stack.image_of(s["title"], st)
    if "dims" in s:
        imp.set_dimensions(*s["dims"])
    if s.get("lut") == "invert":
        imp.color_model = Lut(np.flipud(imp.luts[0].palette))
        imp.luts[0].palette = np.flipud(imp.luts[0].palette)
    if s.get("lut") == "color":
        palette = _colour_palette()
        imp.color_model = Lut(palette)
        imp.luts[0].palette = palette
    if "cal" in s:
        c = s["cal"]
        cal = imp.calibration
        if c.get("signed"):
            cal.set_signed_16bit()
        else:
            cal.set_function(c["func"], c["coeff"], c["unit"], False)
        if "origin" in c:
            cal.x_origin, cal.y_origin = c["origin"]
        if "pixel" in c:
            cal.pixel_width, cal.pixel_height = c["pixel"]
        if "unit_name" in c:
            cal.set_unit(c["unit_name"])
        imp.set_calibration(cal)
    if s.get("color256"):
        imp.image_type = COLOR_256
    if "range" in s:
        imp.set_display_range(*s["range"])
    for key, value in s.get("props", ()):
        imp.set_prop(key, value)
    if "info" in s:
        imp.set_property("Info", s["info"])
    if "composite" in s:
        mode = {"COMPOSITE": 1, "COLOR": 2, "GRAYSCALE": 3}[s["composite"]]
        composite_image.wrap(imp, mode)
        if s.get("lut1"):
            composite_image.set_channel_lut(imp, composite_image.lut_from_color(
                (0, 255, 255)), 1)
    if "slice" in s:
        imp.set_slice(s["slice"])
    return imp


def make_overlay():
    """The JS `makeOverlay()` — four ROIs carrying the three kinds of position ij1 has."""
    a = Roi(1, 1, 4, 3, type=RECTANGLE)
    b = Roi(6, 4, 5, 4, type=RECTANGLE)
    b.set_position(2)
    c = Roi(-2, 3, 5, 5, type=RECTANGLE)
    c.set_position(1, 2, 1)
    d = Roi(9, 7, 6, 6, type=RECTANGLE)
    d.set_position(4)
    return [a, b, c, d]


# ---------------------------------------------------------------------------
# the observables — the same cells as the JS `imageCells`
# ---------------------------------------------------------------------------
def _js(x) -> str:
    """Nashorn prints a Java `double` as a **JavaScript** number, so `1.0` comes out `1`."""
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    if x is None:
        return "-"
    f = float(x)
    if f != f:
        return "NaN"
    if f in (float("inf"), float("-inf")):
        return "Infinity" if f > 0 else "-Infinity"
    if f == int(f) and abs(f) < 1e21:
        return str(int(f))
    return java_double_string(f)


def _md5(data) -> str:
    return hashlib.md5(data).hexdigest()


def _stack_bytes(st):
    return st.volume().tobytes()


def _stack_digest(st):
    if st is None or st.size() == 0:
        return "-"
    if st.width == 0 or st.height == 0:
        return "empty"
    return _md5(_stack_bytes(st))


def _slice_digests(st):
    if st is None or st.size() == 0:
        return "-"
    if st.width == 0 or st.height == 0:
        return "empty"
    return "|".join(_md5(st.volume()[z].tobytes())[:8] for z in range(st.size()))


def _lut_digest(lut):
    return _md5(np.asarray(lut.palette, dtype=np.uint8).T.tobytes())


def _channel_luts(imp):
    if not imp.composite:
        return "-"
    return "|".join(f"{_lut_digest(lut)}@{_js(lut.min or 0.0)}:{_js(lut.max or 0.0)}"
                    for lut in imp.luts)


def _labels(st):
    if st is None or st.size() == 0:
        return "-"
    out = []
    for i in range(1, st.size() + 1):
        label = st.get_slice_label(i)
        if label is None:
            out.append("~")
        elif len(label) > 40:
            out.append(f"len{len(label)}:{_md5(label.encode('utf-8'))[:8]}")
        else:
            out.append(label.replace("\r", " ").replace("\n", " ")
                       .replace("\t", " ").replace("|", " "))
    return "|".join(out)


def _palette(imp):
    """The front processor's palette as 768 planar bytes, digested; `-` for an RGB image.

    **A `None` colour model digests the grey ramp, because ij1's `getColorModel()` builds
    one.** `if (cm==null) makeDefaultColorModel();` (`ImageProcessor.java:159-166`) installs
    `r[i]=g[i]=b[i]=i` (`:2668-2681`) and *then* answers, so the JS's `paletteOf` never sees a
    null for a Byte/Short/Float processor — it sees the ramp, and `e6899eaa…` is that ramp's
    digest in 321 cells of the reference. `-` is right for a `ColorProcessor` only, whose
    model is a `DirectColorModel` and fails the JS's `instanceof IndexColorModel` test.

    A first draft had this backwards: it normalised ij1's ramp **to** `-` rather than building
    PyFiji's, which made the column agree on a value neither side reports and hid the two rows
    where the palettes genuinely differ (`cmp8`, `cmp1`).
    """
    if imp.image_type == COLOR_RGB:
        return "-"
    cm = imp.color_model
    palette = _GREY if cm is None else np.asarray(cm.palette, dtype=np.uint8)
    return _md5(palette.T.tobytes())


#: `ImageProcessor.getDefaultColorModel()`, ImageProcessor.java:2668-2681 — the ramp every
#: unset colour model materialises into. Held once because `_palette` and `_procrop_row` both
#: need it, and a second copy is how the two would drift.
_GREY = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1)


def _cal_cells(c):
    coeff = c.coefficients
    cs = "-" if coeff is None else ",".join(_js(v) for v in coeff)
    return {"calfunc": str(c.function), "calcoeff": cs,
            "calunit": f"{c.value_unit}/{c.unit}",
            "calorigin": f"{_js(c.x_origin)},{_js(c.y_origin)}"
                         f"@{_js(c.pixel_width)},{_js(c.pixel_height)}"}


def _props(imp):
    arr = imp.properties_as_array()
    if not arr:
        return "-"
    pairs = [f"{arr[i]}={_short_value(arr[i + 1])}" for i in range(0, len(arr), 2)]
    return ";".join(sorted(pairs))


def _short_value(v):
    """`shortValue` — a property value abbreviated the way `_info` abbreviates `Info`.

    `crop` writes the current slice's label into a `Slice_Label` **property** (`:318`), so a
    300-character DICOM label arrives here. Before this, the JS wrote it raw and its newlines
    **added rows to the TSV** — see the generator's `row()`, which now escapes every cell
    rather than trusting each column to have done it.
    """
    if v is None:
        return "~"
    v = str(v)
    if len(v) > 40:
        return f"len{len(v)}:{_md5(v.encode('utf-8'))[:8]}"
    return v.replace("\r", "\\n").replace("\n", "\\n").replace("\t", "\\n")


def _info(imp):
    o = imp.get_property("Info")
    if o is None:
        return "-"
    if not isinstance(o, str):
        return "nonstring"
    if len(o) > 40:
        return f"len{len(o)}:{_md5(o.encode('utf-8'))[:8]}"
    return o.replace("\r", "\\n").replace("\n", "\\n").replace("\t", "\\n")


def _roi_cell(roi):
    if roi is None:
        return "-"
    x, y, w, h = roi.bounds_rect()
    return f"t{roi.type} {x},{y} {w}x{h}"


def _overlay_cell(ov):
    if ov is None:
        return "-"
    if not ov:
        return "empty"
    out = []
    for r in ov:
        x, y, w, h = r.bounds_rect()
        out.append(f"t{r.type} {x},{y} {w}x{h} p{r.position}"
                   f" czt{r.c_position()},{r.z_position()},{r.t_position()}")
    return " / ".join(out)


def image_cells(imp):
    if imp is None:
        return {"outcome": "NULL"}
    st = image_stack.stack_of(imp)
    o = {"outcome": "OK", "title": imp.title, "type": str(imp.image_type),
         "bits": str(imp.bit_depth()), "size": f"{imp.width}x{imp.height}",
         "dims": f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}",
         "stacksize": str(imp.stack_size()),
         "hyper": "true" if imp.is_hyperstack() else "false",
         "openhyper": "true" if imp.open_as_hyperstack else "false",
         "composite": "true" if imp.composite else "false",
         "mode": str(imp.display_mode) if imp.composite else "-",
         "luts": _channel_luts(imp),
         "range": "/".join(_js(v) for v in imp.display_range()),
         "palette": _palette(imp),
         "out_md5": _stack_digest(st), "slices": _slice_digests(st),
         "labels": _labels(st), "props": _props(imp), "info": _info(imp),
         "outroi": _roi_cell(imp.roi), "overlay": _overlay_cell(imp.overlay),
         "position": f"{imp.position[0]},{imp.position[1]},{imp.position[2]}"
                     f"@{imp.current_slice}",
         "changes": "true" if imp.changes else "false"}
    o.update(_cal_cells(imp.calibration))
    return o


def _ambient():
    """`abort`, `log` and `error` — the three cells that are not properties of the output.

    Read **after** the row and in the JS's order (`readAbort`, `readLog`, `readError`), because
    the third one drains: `IJ.getErrorMessage()` clears `lastErrorMessage` as it reads
    (`IJ.java:868-872`), so reading it twice loses the message. `_reset_world` is the other half
    and clears all three before the row.

    The escaping is the JS's own — trailing newlines stripped, then every internal run
    collapsed to a literal `\\n` — so a multi-line log stays one TSV cell.
    """
    text = "\n".join(IJ.logs)
    error = IJ.get_error_message()
    return {"abort": "true" if macro.aborted() else "false",
            "log": "-" if not text else _one_line(text),
            "error": "-" if error is None else _one_line(error)}


def _one_line(s):
    return re.sub(r"[\r\n]+", "\\\\n", re.sub(r"[\r\n]+$", "", s))


def _statics():
    return ("T" if duplicator.static_duplicate_stack else "F") + \
           ("T" if duplicator.static_ignore_selection else "F") + \
           ("T" if duplicator.ignore_next_selection else "F")


def _reset_world():
    """Everything a row must not inherit from the row before it."""
    duplicator.reset_statics()
    macro.set_options(None)
    WindowManager.set_temp_current_image(None)
    IJ.logs.clear()
    IJ.last_error_message = None
    macro.reset_abort()


# ---------------------------------------------------------------------------
# one row
# ---------------------------------------------------------------------------
def _dup_row(r):
    """The twelve windowless groups plus `intr`, dispatched on `group`."""
    group, name, roi_name, arg = r["group"], r["specimen"], r["roi"], r["arg"]
    if group == "croproi":
        return _croproi_row(r)
    if group == "ovl":
        return _ovl_row(r)
    if group == "procrop":
        return _procrop_row(r)
    if group == "title":
        return _title_row(r)
    if group == "listen":
        return _listen_row(r)
    _reset_world()
    imp = make_image(name)
    if ROIS[roi_name] is not None:
        imp.roi = ROIS[roi_name]()
    if _wants_overlay(r):
        imp.overlay = make_overlay()
    if _wants_hidden_overlay(r):
        imp.overlay = make_overlay()
        imp.hide_overlay = True
    pre = {"intype": str(imp.image_type),
           "inrange": "/".join(_js(v) for v in imp.display_range()),
           "indims": f"{imp.n_channels}/{imp.n_slices}/{imp.n_frames}"
                     f"@{imp.current_slice}",
           "inroi": _roi_cell(imp.roi), "inpal": _palette(imp)}
    in_md5 = _stack_digest(image_stack.stack_of(imp))
    try:
        out = _invoke(group, imp, arg, r)
        cells = image_cells(out)
    except duplicator.UnclippableRoi as e:
        # The class name leads, because `NOT_ANSWERABLE` is keyed by it and `compare` looks the
        # key up *in* this string. Without it the lookup fell through to `answer[:40]` and the
        # report printed the message with an **empty** reason after it — a skip that named
        # itself and explained nothing.
        return dict(pre, outcome="REFUSED", answer=f"{type(e).__name__}: {e}",
                    in_md5=in_md5)
    except Exception as e:                                  # noqa: BLE001 — a row, not a crash
        cells = {"outcome": "THREW",
                 "answer": f"{_java_name(e)}: {e}" if str(e) else _java_name(e)}
    cal = imp.calibration
    src = (f"{_roi_cell(imp.roi)} cal{_js(cal.x_origin)},{_js(cal.y_origin)}"
           f" s{imp.current_slice}")
    return dict(pre, in_md5=in_md5, srcroi=src, statics=_statics(), **_ambient(), **cells)


def _java_name(e):
    """The exception's Java class name, so a `THREW` row's `answer` matches ij1's."""
    return {"ValueError": "java.lang.IllegalArgumentException",
            "TypeError": "java.lang.ClassCastException",
            "IndexError": "java.lang.ArrayIndexOutOfBoundsException"}.get(
        type(e).__name__, type(e).__name__)


def _wants_overlay(r):
    return "overlay" in r["note"] and "hideOverlay" not in r["note"]


def _wants_hidden_overlay(r):
    return "hideOverlay" in r["note"]


def _invoke(group, imp, arg, r):
    d = duplicator.Duplicator()
    if group == "dup":
        return d.run(imp)
    if group == "crop":
        return d.crop(imp)
    if group == "range":
        first, last = (int(v) for v in arg.split("-"))
        return d.run(imp, first, last)
    if group == "hyper":
        a = [int(v) for v in arg.split(",")]
        return d.run(imp, *a)
    if group == "impdup":
        return imp.duplicate()
    if group == "impcrop":
        if arg == "()":
            return imp.crop()
        return imp.crop_options(None if arg == "null" else arg)
    if group == "cmd":
        return _cmd_row(imp, arg)
    if group == "intr":
        return _intr_row(imp, r)
    raise AssertionError(f"unknown group {group}")


def _cmd_row(imp, arg):
    """The macro door: options on this thread, the image on the thread-local, and the answer
    read back off `WindowManager` because `ImagePlus.show` puts it there.

    **Batch mode, exactly as the JS sets it** (`Interpreter.batchMode = true`), because that is
    the arm of `show()` that makes the output readable without a window — `:496-503`, and
    `ImagePlus.show`'s docstring on why only the second disjunct is reachable. Without it the
    62 `cmd` rows all came back `RuntimeError: ImagePlus.show has no way to open a window`,
    which is the harness's answer and not PyFiji's.
    """
    macro.set_options("" if arg == "<empty>" else arg)
    macro.batch_mode = True
    WindowManager.set_temp_current_image(imp)
    try:
        duplicator.Duplicator().run("")
        out = WindowManager.current_image
        return None if out is imp else out
    finally:
        macro.batch_mode = False
        macro.set_options(None)
        WindowManager.set_temp_current_image(None)


def _crude_measure(text, font=None):
    """A text measurer for a group that is not measuring text.

    `GenericDialog.layout` needs one before `show_dialog` reaches the listener, and
    `tests/test_generic_dialog.measure` — the GDI-backed table — **raises** on any string
    nobody measured, which is every label of this dialog. The `intr` group's cells are titles,
    slice ranges and statics; not one of them is a coordinate. So this returns a plausible
    advance and says out loud that it is not a measurement: a geometry assertion that reached
    for it would be reading 7 px per character, and `docs/wayfinder/dialog-geometry.md` is
    where the real numbers are.
    """
    return 7 * len(text)


def _intr_row(imp, r):
    """The interactive door. PyFiji's `GenericDialog` shows nothing without a listener, so
    `ui/`'s is replaced by one that sets the fields the reference recorded and returns — which
    is what a click through the real dialog would leave behind.

    **Batch mode, as `interactiveRow` sets it**, for the reason `_cmd_row` gives: `show()` has
    to register the output rather than open a window, because that is where the answer is read
    from.
    """
    arg = r["arg"]
    statics = arg.split("statics=")[1][:3]
    duplicator.static_duplicate_stack = statics[0] == "T"
    duplicator.static_ignore_selection = statics[1] == "T"
    duplicator.ignore_next_selection = statics[2] == "T"
    canceled = arg.startswith("cancel")
    shown = []

    def listener(gd):
        shown.append(gd)
        gd.was_canceled = canceled
        gd.was_oked = not canceled
        gd.reset_counters()

    previous = generic_dialog.show_listener
    previous_measurer = generic_dialog.measurer
    generic_dialog.show_listener = listener
    generic_dialog.measurer = lambda: _crude_measure
    macro.batch_mode = True
    WindowManager.set_temp_current_image(imp)
    try:
        out = duplicator.Duplicator().run("")
        current = WindowManager.current_image
        if out is None and current is not imp:
            out = current
        return None if out is imp else out
    finally:
        macro.batch_mode = False
        generic_dialog.show_listener = previous
        generic_dialog.measurer = previous_measurer
        WindowManager.set_temp_current_image(None)


def _croproi_row(r):
    _reset_world()
    imp = None if r["arg"] == "imp=null" else make_image("g8")
    roi = ROIS[r["roi"]]() if ROIS[r["roi"]] is not None else None
    try:
        out = duplicator.Duplicator().crop_roi(imp, roi)
        answer = "null" if out is None else (
            f"{_roi_cell(out)} area{'T' if out.is_area() else 'F'}"
            if r["arg"] != "imp=null" else _roi_cell(out))
    except duplicator.UnclippableRoi as e:
        return {"outcome": "REFUSED", "answer": f"{type(e).__name__}: {e}",
                "inroi": _roi_cell(roi)}
    except Exception as e:                                  # noqa: BLE001
        answer = f"THREW {_java_name(e)}: {e}"
    # The JS reads the ambient three here too (`:1164`) and on no other non-image group, which
    # is right: `cropRoi` is the one funnel that can throw, and a throw is where a stray abort
    # would hide. The other four groups touch neither `Macro` nor `IJ`.
    return dict(_ambient(), outcome="OK", answer=answer, inroi=_roi_cell(roi))


def _ovl_row(r):
    ov = make_overlay()
    door, arg = r["door"], r["arg"]
    if door == "crop(Rectangle)":
        bounds = None if arg == "null" else _parse_rect(arg)
        out = overlay_mod.crop_rect(ov, bounds)
    elif door == "crop(int,int)":
        first, last = (int(v) for v in arg.split("-"))
        out = overlay_mod.crop_slices(ov, first, last)
    else:
        out = overlay_mod.crop_czt(ov, *(int(v) for v in arg.split(",")))
    return {"outcome": "OK", "overlay": _overlay_cell(out),
            "answer": f"n{0 if out is None else len(out)}"}


def _parse_rect(arg):
    """The JS writes `0,0,12,9` for the whole-image case and `2,1,6x5` for the others — two
    spellings of one rectangle, and the survey has to read both rather than guessing."""
    if "x" in arg:
        head, h = arg.rsplit("x", 1)
        x, y, w = head.split(",")
        return int(x), int(y), int(w), int(h)
    x, y, w, h = arg.split(",")
    return int(x), int(y), int(w), int(h)


_PROC_PIXELS = {
    "ByteProcessor": (GRAY8, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 200, 255]),
    "ByteProcessor+cm": (GRAY8, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 200, 255]),
    "ShortProcessor": (GRAY16, [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20000, 65535]),
    "FloatProcessor": (GRAY32, [1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, -20.25, 300]),
    "ColorProcessor": (COLOR_RGB, [0x010203, 0x040506, 0x070809, 0x0a0b0c, 0x0d0e0f,
                                   0x101112, 0x131415, 0x161718, 0x191a1b, 0x1c1d1e,
                                   0xff8040, 0xffffff]),
}


def _procrop_row(r):
    itype, values = _PROC_PIXELS[r["door"]]
    pixels = np.asarray(values, dtype=_DTYPE_FOR_BITS[
        {GRAY8: 8, GRAY16: 16, GRAY32: 32, COLOR_RGB: 24}[itype]]).reshape(3, 4)
    palette = None
    inverted = False
    if r["door"] == "ByteProcessor+cm":
        palette = np.flipud(_GREY)
        inverted = True
    # **`setMinAndMax(3, 40)` on an RGB processor is a pixel edit, not a display setting.**
    # `ColorProcessor.setMinAndMax` builds a 256-entry stretch table out of the two numbers and
    # runs `applyTable` over the pixels (`ColorProcessor.java:161-186`), which also forces the
    # alpha byte opaque. So the harness's own setup line — there to make the *range* observable
    # — rewrites the specimen for one of the five doors, and the reference's five
    # ColorProcessor digests are of stretched pixels. Through `color_processor` rather than
    # because the alternative is five cells excused for a rule ij1 states in one method.
    if itype == COLOR_RGB:
        pixels = color_processor.apply_table(pixels, color_processor.ramp(3.0, 40.0))
        plane = image_processor.Plane(pixels, itype, 3.0, 40.0, palette)
    else:
        plane = image_processor.Plane(pixels, itype, 3.0, 40.0, palette)
    rect = None if r["arg"] == "null" else _parse_rect(r["arg"])
    out = image_processor.crop(plane, rect)
    lo, hi = out.range()
    # `cm` is `getColorModel()`'s class and not the field's, so an unset model is the grey ramp
    # ij1 materialises rather than a null — see `_palette`. `ColorProcessor` is the one that
    # answers `direct`, because its model is a `DirectColorModel` and `createProcessor` gives
    # the crop no model at all (`ColorProcessor.java:98-102`).
    cm = "direct" if itype == COLOR_RGB else "index"
    answer = (f"{out.width}x{out.height} range{_js(lo)}/{_js(hi)} cm{cm} "
              f"inv{'T' if inverted and out.palette is not None else 'F'}")
    dig = "-"
    if out.width > 0 and out.height > 0:
        st = image_stack.Stack(out.width, out.height, itype)
        st.add_slice_processor(out)
        dig = _stack_digest(st)
    return {"outcome": "OK", "answer": answer, "out_md5": dig}


def _title_row(r):
    if r["door"] == "WindowManager.getUniqueName":
        _reset_world()
        imp = make_image("g8")
        raw = r["arg"]
        unique = raw.endswith(" [unique]")
        title = raw[:-len(" [unique]")] if unique else raw
        imp.set_title(title)
        if unique:
            imp.set_prop("UniqueName", "true")
        return {"outcome": "OK", "answer": WindowManager.get_unique_name(imp, title)}
    d = duplicator.Duplicator()
    d.imp = make_image(r["specimen"])
    d.default_title = "DEFAULT-1"
    flags = r["arg"]
    d.duplicate_stack = "dupT" in flags
    d.legacy_macro = "legacyT" in flags
    d.title_changed = "changedT" in flags
    title = d.get_new_title()
    return {"outcome": "OK", "answer": "null" if title is None else title}


def _listen_row(r):
    d = duplicator.Duplicator()
    d.imp = make_image(r["specimen"])
    d.default_title = "DEFAULT-1"
    checkbox_state = "cbT" in r["arg"]
    d.duplicate_stack = checkbox_state
    typed = r["arg"].split("typed=")[1].split(" ")[0]
    gd = generic_dialog.GenericDialog("Duplicate...")
    gd.add_string_field("Title: ", "DEFAULT-1", 15)
    gd.add_checkbox("Duplicate stack", checkbox_state)
    gd.add_string_field("Range:", f"1-{d.imp.stack_size()}")
    d.title_field, d.range_field = gd.string_field[0], gd.string_field[1]
    d.stack_checkbox = gd.checkbox[0]
    d.gd = gd
    d.title_field.text = typed
    which = r["door"].split(".")[1]
    if which == "title":
        d.text_value_changed(d.title_field)
    elif which == "range":
        d.text_value_changed(d.range_field)
    else:
        d.stack_checkbox.state = checkbox_state
        d.item_state_changed()
    return {"outcome": "OK",
            "answer": f"title={d.title_field.text} "
                      f"cb{'T' if d.stack_checkbox.state else 'F'} "
                      f"changed{'T' if d.title_changed else 'F'} "
                      f"dup{'T' if d.duplicate_stack else 'F'}"}


# ---------------------------------------------------------------------------
# the tool
# ---------------------------------------------------------------------------
def read_reference(path=REFERENCE):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_synth() -> int:
    """Print the recipe both sides build from, so a builder divergence is visible before any
    comparison runs — #87's rule."""
    print(f"{len(SPECIMENS)} specimens, {len(ROIS)} selections")
    for name in SPECIMENS:
        st = make_stack(name)
        print(f"  {name:8s} {SPECIMENS[name]['bits']:2d}-bit "
              f"{st.width}x{st.height}x{st.size()}  in_md5={_stack_digest(st)}")
    for name, factory in ROIS.items():
        roi = factory() if factory else None
        print(f"  roi {name:9s} {_roi_cell(roi)}")
    return 0


def compare(paths=(REFERENCE, INTERACTIVE)) -> int:
    bad, declared = [], []
    skipped: collections.Counter[str] = collections.Counter()
    unmeasured: collections.Counter[str] = collections.Counter()
    cells = total = 0
    for path in paths:
        if not os.path.exists(path):
            print(f"  MISSING  {path}")
            return 1
        for r in read_reference(path):
            total += 1
            marker = next((k for k in NO_REFERENCE_ANSWER if k in r["answer"]), None)
            if marker is not None:
                unmeasured[marker] += 1
                continue
            got = _dup_row(r)
            if got.get("outcome") == "REFUSED":
                key = next((k for k in NOT_ANSWERABLE if k in got["answer"]),
                           got["answer"][:40])
                skipped[key] += 1
                continue
            columns = (THREW_COLUMNS if "THREW" in (r["outcome"], got.get("outcome"))
                       else RESULT_COLUMNS)
            if r["group"] in ("dup", "crop", "range", "hyper", "impdup", "impcrop",
                              "cmd", "intr"):
                columns = columns + PRE_COLUMNS
            columns = tuple(c for c in columns if r.get(c) is not None)
            diff = [c for c in columns
                    if str(r[c]) != str(got.get(c, "-") if got.get(c) is not None else "-")]
            cells += len(columns)
            if not diff:
                continue
            key = (r["group"], r["door"], r["specimen"])
            if all((*key, c) in KNOWN_DIVERGENCES for c in diff):
                declared.append((r, got, diff))
            else:
                bad.append((r, got, diff))
    ok = (total - sum(skipped.values()) - sum(unmeasured.values())
          - len(bad) - len(declared))
    print(f"{total} reference rows, {cells} cells: {ok} rows agree, {len(bad)} disagree, "
          f"{len(declared)} diverge by decision, {sum(skipped.values())} not answerable, "
          f"{sum(unmeasured.values())} unmeasured")
    for reason, n in skipped.most_common():
        print(f"    {n:4d}  {reason}: {NOT_ANSWERABLE.get(reason, '')[:120]}")
    for reason, n in unmeasured.most_common():
        print(f"    {n:4d}  NO REFERENCE  {reason}: "
              f"{NO_REFERENCE_ANSWER.get(reason, '')[:120]}")
    for r, got, diff in declared:
        for c in diff:
            print(f'  DECLARED  {r["group"]}/{r["door"]}/{r["specimen"]} {c}: '
                  f'{KNOWN_DIVERGENCES[(r["group"], r["door"], r["specimen"], c)][:120]}')
    for r, got, diff in bad[:30]:
        where = " ".join(f'{c}={r[c]!r}->{got.get(c)!r}' for c in diff)
        print(f'  {r["group"]:8s} {r["door"]:30s} {r["specimen"]:8s} '
              f'{r["roi"]:9s} {r["arg"][:14]:14s} {where[:300]}')
    if len(bad) > 30:
        print(f"  ... and {len(bad) - 30} more")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write-synth", action="store_true",
                    help="print the specimen recipe both sides build from")
    ap.add_argument("--compare", action="store_true",
                    help="diff every cell of both reference tables")
    args = ap.parse_args(argv)
    if args.write_synth:
        return write_synth()
    if args.compare:
        return compare()
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
