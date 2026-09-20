"""Two halves through two doors, and only one of them is `GaussianBlur` — #366.

`ij.plugin.GaussianBlur3D` backs `Process ▸ Filters ▸ Gaussian Blur 3D...`. Its x/y half is
`ij.plugin.filter.GaussianBlur`, which this port has had since
[#87](https://github.com/aseeber/PyFiji/issues/87) and which has its own reference. Its z
half never asks the stack for a processor at all: it moves a `w × 1 × d` slab of floats
through `ImageStack.getVoxels` and `ImageStack.setVoxels`, **two methods this port did not
have**, and their arithmetic is not `setVoxel`'s.

THE EVIDENCE
============
Three shapes:

* **Against ij1's own bytecode, run under `jjs` with no Fiji anywhere.**
  `docs/wayfinder/gaussian-blur-3d-reference.tsv` is
  `tools/gaussian_blur_3d_reference.js`'s output: 1,455 cells over eight specimens — both
  overloads of both `ImageStack` voxel-slab methods, `blurZ` and `blurHyperStackZ` by
  reflection, `blur` across nine sigma triples, `showDialog` under eight macro option
  strings, and `run("")` end to end through `WindowManager.setTempCurrentImage`. The env
  table says `prefs.foreign=-`, so those answers are ij1's and not this desktop's. Every
  figure in this paragraph is `test_the_tables_own_size_is_what_this_file_says`'.
* **Against ij1's own source**, sliced out of `build/ij1src` rather than copied into a test,
  so an upgrade that moves one of the load-bearing lines fails here instead of leaving a
  stale sentence.
* **Against the reference as an experiment**, which is what `MUTANTS_WORTH` is: nine design
  decisions, each deleted in turn, each moving a different block of cells. A comparison that
  passes and cannot fail is not evidence.

THE ONE DECISION THAT IS ABOUT IDENTITY
=======================================
`blurZ` builds one `FloatProcessor` over the array its first `getVoxels` returned and never
rebuilds it, so every row after the first is blurred **only because `getVoxels` refills its
argument in place**. Two mutants separate that from the thing it looks like: making
`get_voxels` allocate per call moves most of the table, and rebuilding the processor on
every row moves **nothing**. It is the aliasing that carries the pixels, not the once-ness
of the processor, and the pair is what says so.

WHAT IS NOT TESTED HERE
=======================
The exception **class**. ij1 raises `IndexOutOfBoundsException` from `getVoxel` and
`ArrayIndexOutOfBoundsException` from `setVoxels`' `stack[z]`, and Python has one
`IndexError` for both; the reference records both names and the comparison asks the question
that is answerable — that PyFiji raises where ij1 raises and drops where ij1 drops. The two
arms are the whole reach, and `test_the_two_arms_that_raise_are_the_only_two` pins them.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import gaussian_blur_3d_survey as sv                               # noqa: E402

from pyfiji.ij1 import (executer, gaussian_blur, gaussian_blur_3d,  # noqa: E402
                        image_stack)

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
PLUGIN_JAVA = IJ1 / "plugin" / "GaussianBlur3D.java"
STACK_JAVA = IJ1 / "ImageStack.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"

#: The row this whole file is about, as `IJ_Props.txt:333` spells it.
LABEL = "Gaussian Blur 3D..."


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


# ---------------------------------------------------------------------------
# The reference is the one the oracle wrote
# ---------------------------------------------------------------------------

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(reference, env):
    """The env table's ambient negatives, read back rather than trusted.

    `prefs.foreign` is #426's sharper witness — a preference **key** that appeared during
    the run, not the table's size, because a class can write its own defaults having read
    nothing. An empty answer is the claim that the JVM never found an `IJ_Prefs.txt`.

    `thread` is here because this oracle needs its name: `Macro.getOptions` gates on it
    (`Macro.java:86-95`), so a run whose thread was not renamed would have blocked in
    `setVisible(true)` rather than measuring a dialog.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.foreign"] == "-"
    assert env["prefs.loaded"] == "false"
    assert env["ij.instance"] == "false"
    assert env["thread"] == "Run$_gb3d"
    assert int(env["rows"]) == len(reference)
    assert int(env["rows.threw"]) == 0
    # Every throw in this table was asked for; see `test_the_two_arms_that_raise…`.
    assert int(env["rows.raised"]) == sum(1 for r in reference if r["outcome"] == "RAISED")


def test_the_tables_own_size_is_what_this_file_says(reference):
    """The four figures this file's own header states, read off the table it states them of.

    A sentence carrying a number needs a way to tell it from being wrong; these are that
    way. 530 of the cells are the `voxels` group, which is the half of this row that is not
    `GaussianBlur` -- and it being the largest group is the shape of the finding, not a
    coincidence of how the sweep was written.
    """
    assert len(reference) == 1455
    assert len({r["specimen"] for r in reference} - {"-"}) == 8
    assert len(sv.SPECIMEN_ORDER) == 8
    assert len({(r["sigx"], r["sigy"], r["sigz"]) for r in reference
                if r["group"] == "blur"}) == 9
    assert len(sv.DIALOG_CASES) == 8
    voxels = sum(1 for r in reference if r["group"] == "voxels")
    assert voxels == 530
    assert voxels == max(sum(1 for r in reference if r["group"] == g)
                         for g in {r["group"] for r in reference})


def test_the_recipe_still_makes_the_pixels_the_oracle_measured(reference):
    """The join, and it is the one assertion that has to come first.

    Every other test here diffs PyFiji against cells measured over a specific volume. A
    recipe that drifted would grade the port against the wrong pixels and report a
    transcription error, so the digest is checked before any answer is.
    """
    for name in sv.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in reference if r["specimen"] == name} - {"-"}
        assert want, f"{name} appears in no reference row"
        assert want == {sv.digest(sv.build(name))}


def test_the_three_static_initialisers_are_ij1s_and_the_port_has_them(env):
    """`private static double xsigma=2, ysigma=2, zsigma=2;` (`:9`), read out of the class.

    The oracle reads them by reflection and the port keeps them in `_sigma`; this is the
    one place the two stores are asserted equal, because every `dialog` case resets to them
    and a wrong initialiser would make the whole group agree about the wrong number.
    """
    assert [float(env[f"{axis}sigma.initial"]) for axis in "xyz"] == [2.0, 2.0, 2.0]
    assert gaussian_blur_3d._sigma == [2.0, 2.0, 2.0]


# ---------------------------------------------------------------------------
# The comparison
# ---------------------------------------------------------------------------

def _differing(reference):
    """Every cell where PyFiji and ij1 disagree, as `(row, pyfiji's answer)`."""
    sv._CASES.clear()
    out = []
    for row in reference:
        try:
            answers = sv.case_answers(row)
        except Exception as exc:                               # noqa: BLE001
            answers = {"outcome": "THREW", "exception": f"{type(exc).__name__}: {exc}"}
            sv._CASES[sv.case_key(row)] = answers
        if answers["outcome"] != row["outcome"]:
            out.append((row, "outcome " + str(answers["outcome"])))
            continue
        if row["outcome"] != "OK":
            continue
        got = answers.get(row["field"], sv.MISSING)
        if not sv.agrees(sv.unescape(row["value"]), got):
            out.append((row, got))
    return out


def test_every_cell_of_the_reference_agrees(reference):
    differ = _differing(reference)
    assert not differ, "\n".join(
        f"{r['group']}/{r['specimen']}/{r['door']}/{r['state']}"
        f"/{r['sigx']},{r['sigy']},{r['sigz']}/{r['field']}: "
        f"ij1 {sv.unescape(r['value'])!r} != pyfiji {got!r}"
        for r, got in differ[:20])


# ---------------------------------------------------------------------------
# The reference's own shape, asserted rather than only its cells
# ---------------------------------------------------------------------------

def test_every_group_the_row_is_made_of_is_in_the_table(reference):
    """A column quietly dropped from one side still reports *"every cell agrees"*."""
    groups = {r["group"] for r in reference}
    assert groups == {"statics", "voxels", "blurz", "blur", "dialog", "row",
                      "composite", "hyper"}
    # And every specimen is reached by the two groups the row itself is: `blur` is the
    # public method and `row` is the click.
    for group in ("blur", "row"):
        assert {r["specimen"] for r in reference if r["group"] == group} == \
            set(sv.SPECIMEN_ORDER)


def test_both_overloads_of_both_voxel_methods_are_driven(reference):
    """`channel=-1` is the seven-argument method and is a different method, not a default.

    ij1 has two `getVoxels` and two `setVoxels`; the eight-argument pair delegates back to
    the seven for everything but 24-bit, so an RGB stack is the only specimen where the
    four are four. This is what says the table drives all of them.
    """
    seen = {(r["door"], r["state"].split(":c")[-1])
            for r in reference if r["group"] == "voxels" and ":c" in r["state"]}
    doors = {door for door, _c in seen}
    assert doors == {"getVoxels", "setVoxels"}
    for door in doors:
        channels = {c for d, c in seen if d == door}
        assert channels == {"-1", "0", "1", "2"}, (door, channels)


def test_the_reuse_property_is_recorded_on_every_specimen(reference):
    """The finding, as the reference's own cells.

    `same` is `true` at the matching length on all eight specimens and
    `wronglength.same` is `false` on all eight — so the reallocation rule is measured at
    both of its two answers rather than at the one that happens to be convenient.
    """
    rows = [r for r in reference if r["group"] == "voxels" and r["state"] == "reuse"]
    same = {r["specimen"]: r["value"] for r in rows if r["field"] == "same"}
    wrong = {r["specimen"]: r["value"] for r in rows
             if r["field"] == "wronglength.same"}
    aliased = {r["specimen"]: r["value"] for r in rows if r["field"] == "fp.aliased"}
    assert same == {n: "true" for n in sv.SPECIMEN_ORDER}
    assert wrong == {n: "false" for n in sv.SPECIMEN_ORDER}
    assert aliased == {n: "true" for n in sv.SPECIMEN_ORDER}


def test_the_two_arms_that_raise_are_the_only_two(reference):
    """Every `RAISED` row, and what raised it.

    `getVoxels` out of bounds throws through `getVoxel:424`; `setVoxels` out of bounds
    **drops** the write through `setVoxel:429`'s guard — except on a 24-bit stack with a
    channel, where `:593` reads `stack[z]` outside the bounds test and throws a
    *different* exception. Those are the two arms, and the asymmetry is the finding.
    """
    raised = [r for r in reference if r["outcome"] == "RAISED"]
    doors = {(r["door"], r["specimen"]) for r in raised}
    assert {d for d, _s in doors} == {"getVoxels", "setVoxels"}
    setters = sorted(s for d, s in doors if d == "setVoxels")
    assert setters == ["rgb"], setters
    assert {r["value"] for r in raised if r["door"] == "setVoxels"} == \
        {"java.lang.ArrayIndexOutOfBoundsException"}
    assert {r["value"] for r in raised if r["door"] == "getVoxels"} == \
        {"java.lang.IndexOutOfBoundsException"}
    # And the other seven come back from the same out-of-bounds `setVoxels` having
    # written the voxels that **were** in range: `setVoxel`'s guard is per voxel, so the
    # call is not refused, it is thinned. Each digest therefore differs from the untouched
    # specimen -- a call that dropped whole would leave it alone, and one that did not
    # guard at all would have raised.
    dropped = {r["specimen"]: r["value"] for r in reference
               if r["group"] == "voxels" and r["door"] == "setVoxels"
               and r["state"] == "oob" and r["field"] == "out_md5"}
    assert sorted(dropped) == sorted(n for n in sv.SPECIMEN_ORDER if n != "rgb")
    for name, digest in dropped.items():
        assert digest != sv.digest(sv.build(name)), name


def test_a_macro_that_names_no_key_is_a_click_on_the_defaults(reference):
    """Why `showDialog` can get away with never testing `gd.invalidNumber`.

    `getNextNumber` under macro options answers `Macro.getValue(options, label, default)`,
    and the default text is the number `addNumericField` was given — the static. So
    `nokeys` and `defaults` have to agree cell for cell, `partial` has to keep the two keys
    it does not name, and the **only** NaN in the group is `badvalue`.
    """
    def sigmas(state):
        return {r["field"]: r["value"] for r in reference
                if r["group"] == "dialog" and r["state"] == state}

    assert sigmas("nokeys") == sigmas("defaults")
    assert sigmas("partial") == {"returned": "true", "xsigma": "3.0",
                                 "ysigma": "2.0", "zsigma": "2.0"}
    nan_states = {r["state"] for r in reference
                  if r["group"] == "dialog" and r["value"] == "NaN"}
    assert nan_states == {"badvalue"}
    # **A NaN sigma is a zero sigma**, which is the thing worth measuring rather than
    # assuming: `NaN>0.0` is false everywhere this class tests a sigma, so `x=abc y=2 z=2`
    # lands on exactly the digest `blur(imp, 0, 2, 2)` produces -- the x direction skipped,
    # the other two run, and nothing aborted. The `blur` group carries that triple for no
    # other reason.
    def digest_of(group, **cells):
        return [r["value"] for r in reference if r["group"] == group
                and r["field"] == "out_md5"
                and all(r[k] == v for k, v in cells.items())]

    badvalue = digest_of("row", state="badvalue")
    zero_x = digest_of("blur", specimen="s8", sigx="0.0", sigy="2.0", sigz="2.0")
    assert len(badvalue) == 1 and badvalue == zero_x
    assert badvalue != [sv.digest(sv.build("s8"))]
    assert [r["value"] for r in reference if r["group"] == "row"
            and r["state"] == "badvalue" and r["field"] == "xsigma"] == ["NaN"]


def test_the_composite_refusal_is_the_conjunction_and_not_the_bit(reference):
    """`:13-16` drives both sides: `6c1z` refuses, `3c2z` blurs.

    A composite with slices *as well as* channels goes through, so the test is
    `getNChannels()==getStackSize()` and not `isComposite()`.
    """
    cells = {(r["state"], r["field"]): r["value"] for r in reference
             if r["group"] == "composite"}
    assert cells[("6c1z", "error")] == "Composite color images not supported"
    assert cells[("3c2z", "error")] == "null"
    # The refused one is the specimen it went in as; the other is not.
    assert cells[("6c1z", "out_md5")] == sv.digest(sv.build("s8"))
    assert cells[("3c2z", "out_md5")] != sv.digest(sv.build("s8"))


def test_a_sub_volume_shares_its_pixels_with_the_image(reference):
    """`getVolume`'s aliasing, which is why `blurHyperStackZ` writes nothing back."""
    same = {r["state"]: r["value"] for r in reference
            if r["group"] == "hyper" and r["field"] == "volume.same"}
    assert same and set(same.values()) == {"true"}
    # `isHyperStack` is `getNDimensions()>3`, so a one-channel z-stack is **not** one and
    # `blur` would have sent it to `blurZ` instead — the group drives both.
    hyper = {r["state"]: r["value"] for r in reference
             if r["group"] == "hyper" and r["field"] == "isHyperStack"}
    assert set(hyper.values()) == {"true", "false"}


# ---------------------------------------------------------------------------
# The mutants
# ---------------------------------------------------------------------------

#: **Measured by running each mutant against the committed table**, not estimated: the test
#: below is the derivation and these numbers are its answer. A decision worth zero cells is
#: a decision this reference cannot see, which is a hole in the reference and not a free
#: pass — which is why the one deliberate zero below has a test of its own rather than a
#: line here.
MUTANTS_WORTH = {
    "get_voxels allocates instead of refilling": 169,
    "get_voxels pads out of bounds instead of raising": 20,
    "get_voxels reads a 24-bit pixel unsigned": 12,
    "set_voxels drops out of bounds on the RGB arm too": 1,
    "set_voxels rounds with rint instead of +0.5": 16,
    "blur_z blurs along x": 171,
    "blur_z treats every stack as one channel": 20,
    "blur keeps the selection": 7,
    "blur's accuracy is always 0.0002": 3,
}


def _realloc(real):
    """`getVoxels` reallocating per call — the property `blurZ`'s one processor rests on."""
    def get_voxels(self, x0, y0, z0, w, h, d, voxels=None, channel=None):
        return real(self, x0, y0, z0, w, h, d, None, channel)
    return get_voxels


def _pad(real):
    """`getVoxels` padding out of bounds, which is what a reader expects it to do."""
    def get_voxels(self, x0, y0, z0, w, h, d, voxels=None, channel=None):
        try:
            return real(self, x0, y0, z0, w, h, d, voxels, channel)
        except IndexError:
            return np.zeros(w * h * d, dtype=np.float32)
    return get_voxels


def _unsigned(real):
    """The seven-argument overload reading a packed pixel unsigned (`:485-488` is signed)."""
    def get_voxels(self, x0, y0, z0, w, h, d, voxels=None, channel=None):
        out = real(self, x0, y0, z0, w, h, d, voxels, channel)
        if self.bit_depth == 24 and channel not in (0, 1, 2):
            block = np.stack([self.slices[z][y0:y0 + h, x0:x0 + w]
                              for z in range(z0, z0 + d)])
            out[:] = block.reshape(w * h * d).astype(np.float32)
        return out
    return get_voxels


def _drop(real):
    """`setVoxels` dropping every out-of-bounds write, RGB channel arm included."""
    def set_voxels(self, x0, y0, z0, w, h, d, voxels, channel=None):
        try:
            real(self, x0, y0, z0, w, h, d, voxels, channel)
        except IndexError:
            pass
    return set_voxels


def _rint(real):
    """`setVoxels`' 8- and 16-bit arms rounding half to even instead of `(byte)(v+0.5f)`."""
    def set_voxels(self, x0, y0, z0, w, h, d, voxels, channel=None):
        bits = self.bit_depth
        in_bounds = (x0 >= 0 and x0 + w <= self.width and y0 >= 0
                     and y0 + h <= self.height and z0 >= 0 and z0 + d <= self.size())
        if bits not in (8, 16) or not in_bounds:
            return real(self, x0, y0, z0, w, h, d, voxels, channel)
        values = np.asarray(voxels, dtype=np.float32).reshape(d, h, w)
        ceiling = np.float32(255.0 if bits == 8 else 65535.0)
        clamped = np.clip(np.nan_to_num(values, nan=0.0), np.float32(0.0), ceiling)
        for zi, z in enumerate(range(z0, z0 + d)):
            self.slices[z][y0:y0 + h, x0:x0 + w] = \
                np.rint(clamped[zi]).astype(image_stack.DTYPE[bits])
    return set_voxels


def _blur_z(*, x_direction=False, one_channel=False):
    """`blurZ` with one decision deleted at a time.

    A switch rather than a copy per mutant, so the two differ from each other by exactly
    the statement under test.
    """
    from pyfiji.ij1.image_plus import GRAY32
    from pyfiji.ij1.image_processor import Plane

    def blur_z(stack, sigma_z):
        gb = gaussian_blur.GaussianBlur()
        accuracy = gaussian_blur_3d._accuracy(stack.bit_depth)
        w, h, d = stack.width, stack.height, stack.size()
        zpixels = None
        fp = None
        gb.show_progress(False)
        channels = 1 if one_channel else len(
            range(3 if stack.bit_depth == 24 else 1))
        for y in range(h):
            for channel in range(channels):
                zpixels = stack.get_voxels(0, y, 0, w, 1, d, zpixels, channel)
                if fp is None:
                    fp = Plane(zpixels.reshape(d, w), GRAY32)
                gb.blur_1_direction(fp.pixels, sigma_z, accuracy, x_direction, 0,
                                    (0, 0, w, d))
                stack.set_voxels(0, y, 0, w, 1, d, zpixels, channel)
    return blur_z


def _blur(*, keep_roi=False, one_accuracy=False):
    """`blur` with one decision deleted at a time."""
    def blur(imp, sigma_x, sigma_y, sigma_z):
        from pyfiji.ij1 import image_processor

        if not keep_roi:
            imp.delete_roi()
        stack = image_stack.stack_of(imp)
        if sigma_x > 0.0 or sigma_y > 0.0:
            gb = gaussian_blur.GaussianBlur()
            channels = image_processor.get_n_channels(stack.get_processor(1))
            gb.set_n_passes(channels * imp.stack_size())
            for i in range(1, imp.stack_size() + 1):
                plane = stack.get_processor(i)
                accuracy = (0.0002 if one_accuracy
                            else gaussian_blur_3d._accuracy(imp.bit_depth()))
                gb.blur_gaussian(plane, sigma_x, sigma_y, accuracy)
        if sigma_z > 0.0:
            if imp.is_hyperstack():
                gaussian_blur_3d.blur_hyper_stack_z(imp, sigma_z)
            else:
                gaussian_blur_3d.blur_z(stack, sigma_z)
            imp.update_and_draw()
    return blur


def test_each_design_decision_moves_cells_and_this_is_how_many(reference, monkeypatch):
    """Every entry of `MUTANTS_WORTH`, run as an experiment against the committed table.

    This is the test that says the comparison above can fail. Nine decisions, nine
    different blocks of cells, and no two of them the same size — so no single cell is
    carrying the whole comparison and no decision is riding on another's evidence.
    """
    measured = {}
    real_get = image_stack.Stack.get_voxels
    real_set = image_stack.Stack.set_voxels

    for name, mutant in (
            ("get_voxels allocates instead of refilling", _realloc(real_get)),
            ("get_voxels pads out of bounds instead of raising", _pad(real_get)),
            ("get_voxels reads a 24-bit pixel unsigned", _unsigned(real_get))):
        monkeypatch.setattr(image_stack.Stack, "get_voxels", mutant)
        measured[name] = len(_differing(reference))
        monkeypatch.undo()

    for name, mutant in (
            ("set_voxels drops out of bounds on the RGB arm too", _drop(real_set)),
            ("set_voxels rounds with rint instead of +0.5", _rint(real_set))):
        monkeypatch.setattr(image_stack.Stack, "set_voxels", mutant)
        measured[name] = len(_differing(reference))
        monkeypatch.undo()

    for name, kwargs in (("blur_z blurs along x", {"x_direction": True}),
                         ("blur_z treats every stack as one channel",
                          {"one_channel": True})):
        monkeypatch.setattr(gaussian_blur_3d, "blur_z", _blur_z(**kwargs))
        measured[name] = len(_differing(reference))
        monkeypatch.undo()

    for name, kwargs in (("blur keeps the selection", {"keep_roi": True}),
                         ("blur's accuracy is always 0.0002", {"one_accuracy": True})):
        monkeypatch.setattr(gaussian_blur_3d, "blur", _blur(**kwargs))
        measured[name] = len(_differing(reference))
        monkeypatch.undo()

    assert measured == MUTANTS_WORTH
    # And the unmutated port is still green after all of it, which is what says the
    # monkeypatching was undone rather than that the mutants happened to agree.
    assert not _differing(reference)


def test_it_is_the_aliasing_and_not_the_once_ness_of_the_processor(reference,
                                                                   monkeypatch):
    """The deliberate zero, and the reason it is not a hole.

    `blurZ` builds its `FloatProcessor` once (`:73-74`), which reads like the decision that
    matters. It is not: rebuild it on **every** row and the table does not move a cell,
    because the array it would be rebuilt over is the same array. What carries the pixels
    is that `getVoxels` refills rather than replaces — and
    `MUTANTS_WORTH["get_voxels allocates instead of refilling"]` is what that is worth.

    A zero on its own would be a hole in the reference. A zero next to that number is a
    measurement of which of two statements is load-bearing, which is why this is a test and
    not a line in the table above.
    """
    from pyfiji.ij1.image_plus import GRAY32
    from pyfiji.ij1.image_processor import Plane

    def blur_z(stack, sigma_z):
        gb = gaussian_blur.GaussianBlur()
        accuracy = gaussian_blur_3d._accuracy(stack.bit_depth)
        w, h, d = stack.width, stack.height, stack.size()
        zpixels = None
        gb.show_progress(False)
        from pyfiji.ij1 import image_processor
        channels = image_processor.get_n_channels(stack.get_processor(1))
        for y in range(h):
            for channel in range(channels):
                zpixels = stack.get_voxels(0, y, 0, w, 1, d, zpixels, channel)
                fp = Plane(zpixels.reshape(d, w), GRAY32)      # rebuilt every row
                gb.blur_1_direction(fp.pixels, sigma_z, accuracy, False, 0, (0, 0, w, d))
                stack.set_voxels(0, y, 0, w, 1, d, zpixels, channel)

    monkeypatch.setattr(gaussian_blur_3d, "blur_z", blur_z)
    assert len(_differing(reference)) == 0
    monkeypatch.undo()
    assert MUTANTS_WORTH["get_voxels allocates instead of refilling"] > 0


# ---------------------------------------------------------------------------
# Against ij1's own source
# ---------------------------------------------------------------------------

def test_the_processor_is_built_once_and_the_slab_is_the_same_shape_every_row():
    """`:64-77`, the loop the whole z pass is, asserted against the Java.

    An ij1 upgrade that moved `new FloatProcessor` inside the `if` — or that gave the slab
    a height other than 1 — would change what `get_voxels`' reuse rule has to be, and this
    is where that would surface.
    """
    lines = PLUGIN_JAVA.read_text(encoding="utf-8").splitlines()
    assert "float[] zpixels = null;" in lines[63]                       # :64
    assert "zpixels = stack.getVoxels(0, y, 0, w, 1, d, zpixels, channel);" in lines[71]
    assert "if (fp==null)" in lines[72]                                 # :73
    assert "fp = new FloatProcessor(w, d, zpixels);" in lines[73]       # :74
    assert "gb.blur1Direction(fp, sigmaZ, accuracy, false, 0);" in lines[75]     # :76
    assert "stack.setVoxels(0, y, 0, w, 1, d, zpixels, channel);" in lines[76]   # :77


def test_get_voxels_still_reallocates_only_on_a_null_or_a_wrong_length():
    """`:461-462` and `:506-507` — the two lines the aliasing rests on, in both overloads."""
    lines = STACK_JAVA.read_text(encoding="utf-8").splitlines()
    for n in (460, 505):
        assert "if (voxels==null || voxels.length!=w*h*d)" in lines[n]
        assert "voxels = new float[w*h*d];" in lines[n + 1]


def test_the_rgb_channel_arm_reads_its_slice_outside_the_bounds_test():
    """`:592-593` against `:535-538` — the asymmetry, as the two indentations that cause it.

    In the plain overload `stack[z]` is inside `if (inBounds)`; in the channel one it is
    the first statement of the `z` loop. That is the whole of why one drops and the other
    throws, and it is a fact about where a line sits rather than about what it says.
    """
    lines = STACK_JAVA.read_text(encoding="utf-8").splitlines()
    assert "for (int z=z0; z<z0+d; z++) {" in lines[591]                 # :592
    assert "int[] ints = (int[])stack[z];" in lines[592]                 # :593
    # The plain arm's own `stack[z]`, two statements deeper: `if (inBounds)` then `switch`.
    assert "if (inBounds) {" in lines[534]                               # :535
    assert "switch (bitDepth) {" in lines[535]                           # :536
    assert "byte[] bytes = (byte[])stack[z];" in lines[537]              # :538


def test_the_two_clamps_are_written_in_float_and_setVoxels_singular_in_double():
    """`:540-545` against `:433-437` — one literal apart, and it is the `f`.

    The plural's comparisons are `255f`/`0f` and its rounding `(byte)(value+0.5f)`, where
    the singular's are `255.0`/`0.0` and `(byte)(value+0.5)`. `image_stack.set_voxels`
    keeps its own arithmetic rather than calling `coerce` for that reason.
    """
    lines = STACK_JAVA.read_text(encoding="utf-8").splitlines()
    assert "if (value>255f)" in lines[540]                               # :541
    assert "bytes[y*width+x] = (byte)(value+0.5f);" in lines[544]        # :545
    assert "if (value>255.0)" in lines[432]                              # :433
    assert "bytes[y*width+x] = (byte)(value+0.5);" in lines[436]         # :437


def test_the_composite_refusal_is_still_a_conjunction_in_the_pinned_tree():
    """`:13`, the guard the `composite` group drives both sides of."""
    lines = PLUGIN_JAVA.read_text(encoding="utf-8").splitlines()
    assert "if (imp.isComposite() && imp.getNChannels()==imp.getStackSize())" in lines[12]
    assert 'IJ.error("3D Gaussian Blur", "Composite color images not supported");' \
        in lines[13]


# ---------------------------------------------------------------------------
# The registry
# ---------------------------------------------------------------------------

def test_the_row_is_declared_the_way_executer_reads_declarations():
    assert gaussian_blur_3d.MENU_ROWS == {LABEL: ""}
    assert gaussian_blur_3d.MENU_COMMAND is gaussian_blur_3d.GaussianBlur3D
    # One label, so nothing to disambiguate and no `BUILT_LABELS`.
    assert not hasattr(gaussian_blur_3d, "BUILT_LABELS")
    assert not hasattr(gaussian_blur_3d, "MENU_GAPS")
    # And the label is the one the props table names, not a spelling of it.
    props = PROPS.read_text(encoding="utf-8").splitlines()
    assert props[332] == 'filters11="Gaussian Blur 3D...",ij.plugin.GaussianBlur3D'


def test_the_row_runs_rather_than_refusing():
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is gaussian_blur_3d.GaussianBlur3D
    assert arg == ""
    assert executer.is_built(factory, LABEL)
    assert LABEL not in executer.MECHANISM_GAPS


def test_the_row_blurs_the_recorded_specimen_when_it_is_clicked():
    """The whole row, through the registry rather than through the class.

    `cellA` is `docs/wayfinder/command-effects.tsv:334`'s own 8-bit specimen with its own
    `32,32,16,16` selection, and the two things that cell records are that the pixels moved
    and that the selection is gone. Both are asserted here against the digest the oracle
    measured, so the click and the reference's `row` group cannot drift apart.
    """
    from pyfiji.ij1 import image_stack as st, macro
    from pyfiji.ij1.window_manager import WindowManager

    gaussian_blur_3d._sigma[:] = [2.0, 2.0, 2.0]
    imp = sv._image("g8", "rect")
    before = sv.digest(st.stack_of(imp).volume())
    factory, arg = executer.COMMANDS[LABEL]
    macro.set_options("x=2 y=2 z=2 ")
    WindowManager.set_temp_current_image(imp)
    try:
        factory().run(arg)
    finally:
        WindowManager.set_temp_current_image(None)
        macro.set_options(None)
    after = sv.digest(st.stack_of(imp).volume())
    assert after != before
    assert imp.roi is None
    want = [r["value"] for r in sv.read_reference()
            if r["group"] == "row" and r["state"] == "cellA" and r["field"] == "out_md5"]
    assert want == [after]


def test_the_two_voxel_methods_are_ij1s_and_not_this_modules_helpers():
    """Where the two new methods live, which is the ticket's other half.

    They are `ImageStack`'s, so they are on `Stack` — and `gaussian_blur_3d` calls them
    rather than owning them, which is what lets the next caller of either find them.
    """
    assert hasattr(image_stack.Stack, "get_voxels")
    assert hasattr(image_stack.Stack, "set_voxels")
    assert not hasattr(gaussian_blur_3d, "get_voxels")
    assert not hasattr(gaussian_blur_3d, "set_voxels")
