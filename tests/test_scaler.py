"""PyFiji's `Image ▸ Scale...` row against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/scaler-reference.tsv` — 420 rows measured by
`tools/scaler_reference.js`, which drives `ij.plugin.Scaler`, `ImageProcessor.scale` and
`StackProcessor.scale` under the bundled JRE's `jjs` with **no Fiji running and no file
opened**. Findings in `docs/wayfinder/scaler-rows.md`
([#379](https://github.com/aseeber/PyFiji/issues/379)).

Three tiers, failing differently on purpose — `test_shadows.py`'s arrangement:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it, run as experiments on the committed table: break the rule, count the cells
  that move. A rule whose breach moves nothing is not a rule on this evidence, and saying so
  is the point of running them rather than asserting them.
- **The named absences and the fork** — the one interpolation this port refuses, the
  crash ij1 takes on a one-pixel image, and the two doors `Create new window` chooses
  between.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import scaler_survey as scs                                      # noqa: E402

from pyfiji.ij1 import executer, image_plus, image_processor     # noqa: E402
from pyfiji.ij1 import scaler, stack_processor                   # noqa: E402
from pyfiji.ij1.image_processor import Plane                     # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                  # noqa: E402

REF = scs.read_reference()
ENV = scs.read_env()
GROUPS = sorted({r["group"] for r in REF})

#: The four groups whose subject is `image_processor.scale` and nothing above it, so an
#: experiment can replay them without a dialog, a `WindowManager` or an `ImagePlus`.
PIXEL_GROUPS = ("scale", "roi", "bg", "lut")


def _plane(row):
    palette = scs._inverted_palette() if row.get("state") == "invertedLut" else None
    plane = Plane(scs.build(row["specimen"]),
                  scs.IMAGE_TYPE[scs.SPECIMENS[row["specimen"]][0]], palette=palette)
    if row.get("state") == "setMinAndMax":
        plane = plane.like(plane.pixels, dmin=4.0, dmax=9.0)
    return plane


def _args(row):
    """The five arguments `image_processor.scale` takes, read off a reference row."""
    return dict(
        x_scale=float(row["xscale"]), y_scale=float(row["yscale"]),
        rect=None if row["roi"] == "-" else scs.ROIS[row["roi"]],
        method=list(image_processor.INTERPOLATION_METHODS).index(row["method"]),
        background=None if row["bg"] in ("unset", "-") else float(row["bg"]),
    )


def _divergences(rows):
    """Every cell of `rows` where PyFiji and the reference disagree, as printable text."""
    out = []
    for row in rows:
        ours = scs.pyfiji_row(row)
        where = (f"{row['group']}/{row['specimen']}/{row['method']}"
                 f"/{row['xscale']}x{row['yscale']}/{row['roi']}/{row['state']}")
        if ours["outcome"] == "REFUSED":
            continue
        for column in scs.RESULT_COLUMNS:
            if row[column] != ours[column]:
                out.append(f"{where} {column}: ij1 {row[column]!r} "
                           f"!= PyFiji {ours[column]!r}")
    return out


# ---------------------------------------------------------------------------
# 1. Against the committed reference
# ---------------------------------------------------------------------------

def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The join, asserted before any answer is compared against any other answer.

    Both languages build the specimens from `SPECIMENS`, and nothing is committed but the
    *answers*. So an edit to a fill would re-baseline 420 rows silently — every one of them
    still internally consistent and every one of them about a different image. `in_md5` is
    what makes that a red digest instead, and this test is where it is read.
    """
    for name in scs.SPECIMENS:
        want = {r["in_md5"] for r in REF if r["specimen"] == name} - {"-"}
        assert want, f"{name} is in the recipe and in no reference row"
        assert want == {scs.digest(scs.build(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over `RESULT_COLUMNS` of every row in it.

    Driven through `scaler_survey.pyfiji_row`, which is also what `--compare` uses — two
    spellings of *"what PyFiji answers"* is how a survey and a suite drift, and a drift here
    would read as ij1 having changed its mind.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows
    assert _divergences(rows) == []


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has lost a column still reports that every cell agrees.

    So the population is pinned as well as the answers: the row count, the per-group counts,
    and the lists whose *membership* is load-bearing rather than incidental.
    """
    assert len(REF) == 420
    counts = {g: len([r for r in REF if r["group"] == g]) for g in GROUPS}
    assert counts == {
        # three methods x eight specimens x ten factor pairs
        "scale": 240,
        # two methods x three rectangles x four specimens x four factor pairs, plus the
        # two that put the effect reference's own 16x16 selection on the 64x64 specimen
        "roi": 98,
        # three backgrounds x four specimens x two methods, plus the two that move the
        # display range instead — which is the half `setBackgroundValue` cannot reach
        "bg": 26,
        # the two conjuncts of `!bgColorSet && isInvertedLut()`, both ways
        "lut": 4,
        # `setInterpolationMethod` -> `getInterpolate` -> `setInterpolate`, three methods
        "interp": 3,
        # the nine class statics at their field initialisers
        "statics": 9,
        "dialog": 16,
        "row": 8,
        # three methods, whole image and one selection
        "stackscale": 6,
        "newstack": 10,
    }
    # **The two degenerate shapes, named rather than counted.** A 1-wide image and a 1-tall
    # one are the only inputs that reach `ImageProcessor.scale`'s missing bounds check, and
    # dropping either leaves the table the same size and stops it testing the crash.
    assert scs.SPECIMENS["col8"][2] == 1 and scs.SPECIMENS["row8"][1] == 1
    # And the four pixel types, because `scale` is four overrides and a table that had lost
    # one would still be green.
    assert {scs.SPECIMENS[n][0] for n in scs.SPECIMENS} == {8, 16, 32, 24}
    # Both halves of the `(xScale>1.0) && (yScale>1.0)` conjunction, or the experiment below
    # has nothing to move.
    factors = {(float(r["xscale"]), float(r["yscale"])) for r in REF
               if r["group"] in PIXEL_GROUPS}
    assert (1.5, 0.5) in factors and (0.5, 1.5) in factors
    # **And a factor whose reciprocal is not an integer**, which the whole `stackscale`
    # group turned out to need: at `0.5` every destination pixel maps to an exact source
    # pixel, so `Bilinear` and `None` cannot disagree — see
    # `test_a_half_scale_cannot_tell_the_interpolations_apart`.
    assert any(1.0 / x != int(1.0 / x) for x, _ in factors if 0.0 < x < 1.0)


def test_the_reference_header_is_the_columns_the_survey_names():
    """`COLUMNS` and the committed header, in order — the other half of the shape check."""
    with scs.REFERENCE.open(encoding="utf-8", newline="") as fh:
        header = fh.readline().rstrip("\n").split("\t")
    assert tuple(header) == scs.COLUMNS
    assert set(scs.RESULT_COLUMNS) < set(scs.COLUMNS)


def test_the_run_that_produced_the_reference_measured_ij1_and_not_this_machine():
    """The env table, which is the reference's own account of the JVM it was taken in.

    `prefs.foreign` is #426's sharpening of #89's rule: resolving some ij1 classes loads
    this machine's `IJ_Prefs.txt`, and a reference taken that way is about the machine — but
    `PointRoi`'s static initialiser writes two keys without reading anything, so the witness
    is the key **set** and not its size. `ij.instance` is this oracle's own: with no
    `ImageJ` behind the JVM, `IJ.error` is a `System.out.println` (`IJ.java:816-817`) rather
    than a modal dialog, which is what let the dialog's refusals be measured.
    """
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["prefs.keysBefore"] == ENV["prefs.keysAfter"] == "0"
    assert ENV["prefs.foreign"] == "-"
    assert ENV["ij.instance"] == "null"
    # **The thread was renamed, and that is a precondition rather than a detail.**
    # `Macro.getOptions` gates on the name (`Macro.java:86-95`), so a run that skipped it
    # would have blocked inside a real modal `setVisible(true)` — `measuring.md` §3.
    assert ENV["thread.name"] == "Run$_scaler"
    assert ENV["rows"] == "420"
    assert ENV["rows.ok"] == "384" and ENV["rows.threw"] == "36"


# ---------------------------------------------------------------------------
# 2. The rules a reimplementation gets wrong with the reference in front of it
# ---------------------------------------------------------------------------

def _answerable(rows):
    """The rows an experiment can replay: the pixel groups PyFiji does not refuse."""
    out = []
    for row in rows:
        if row["outcome"] != "OK":
            continue
        try:
            image_processor.scale(_plane(row), **_args(row))
        except NotTranscribed:
            continue
        out.append(row)
    return out


PIXEL_ROWS = _answerable([r for r in REF if r["group"] in PIXEL_GROUPS])


def _cells_moved(answer):
    """How many `out_md5` cells of the pixel groups a wrong implementation would change."""
    moved = 0
    for row in PIXEL_ROWS:
        try:
            got = scs.digest(answer(row).pixels)
        except Exception:                                # noqa: BLE001
            moved += 1
            continue
        if got != row["out_md5"]:
            moved += 1
    return moved


def test_the_fill_value_forks_by_pixel_type_and_neither_single_answer_survives(monkeypatch):
    """`scale`'s one statement that is four statements — the module's third section.

    Byte and RGB fill an unreachable destination pixel with `bgColor`; short and float fill
    it with `getMin()`, the bottom of the *display range*. A reimplementation that picked
    either answer for all four types is what this pins, by installing both misreadings over
    `_scale_background` and counting the cells each one moves.
    """
    real = image_processor._scale_background
    assert len(PIXEL_ROWS) >= 200

    def always_byte_background(plane, bg_color):
        """The byte arm's answer for all four types."""
        value = image_processor.BYTE_BACKGROUND if bg_color is None else int(bg_color)
        return np.int64(value)

    def always_display_min(plane, bg_color):
        """The short and float arms' answer for all four types."""
        return np.float64(plane.range()[0])

    monkeypatch.setattr(image_processor, "_scale_background", always_byte_background)
    byte_everywhere = _cells_moved(lambda row: image_processor.scale(_plane(row),
                                                                     **_args(row)))
    monkeypatch.setattr(image_processor, "_scale_background", always_display_min)
    minimum_everywhere = _cells_moved(lambda row: image_processor.scale(_plane(row),
                                                                        **_args(row)))
    monkeypatch.setattr(image_processor, "_scale_background", real)
    assert _cells_moved(lambda row: image_processor.scale(_plane(row), **_args(row))) == 0
    assert byte_everywhere > 0
    assert minimum_everywhere > 0


def test_the_expand_arm_is_a_conjunction_and_an_or_would_move_the_mixed_factors():
    """`if ((xScale>1.0) && (yScale>1.0))` (`:905`), which decides the destination box.

    `1.5 x 0.5` and `0.5 x 1.5` are in the table for this: under `&&` they take the `else`
    and write inside the selection; under `||` they would re-centre a larger box on it. The
    experiment is the misreading, and the count is what says the table can see it.
    """
    moved = 0
    for row in PIXEL_ROWS:
        plane = _plane(row)
        args = _args(row)
        x_scale, y_scale = args["x_scale"], args["y_scale"]
        if not (x_scale > 1.0 or y_scale > 1.0) or (x_scale > 1.0 and y_scale > 1.0):
            continue
        # The `||` reading, written out: expand the rectangle the way the `&&` arm does.
        x, y, w, h = image_processor.set_roi(plane, args["rect"])
        got = image_processor.scale(plane, **args)
        widened = image_processor.scale(plane, **dict(args, rect=(
            max(0, int(x + w / 2.0 - (w / 2.0) * max(x_scale, 1.0))), y, w, h)))
        if scs.digest(got.pixels) != scs.digest(widened.pixels):
            moved += 1
    assert moved > 0


def test_a_half_scale_cannot_tell_the_interpolations_apart_and_the_recorded_cell_is_one():
    """A factor of `0.5` maps every destination pixel to an **exact** source pixel.

        xs = (x - xCenter)/xScale + xCenter

    With `xScale = 0.5` that is `2x - xCenter`, and `xCenter` is `roiX + roiWidth/2.0` —
    a half-integer only when the selection's width is odd. For the even widths every
    specimen here has, `xs` is an integer, both bilinear fractions are zero, and
    `getInterpolatedPixel` returns the corner it was standing on.

    **So `docs/wayfinder/command-effects.tsv:216` cannot see the interpolation choice at
    all.** Its selection is `32,32,16,16` and its factors are `0.5, 0.5`, which is exactly
    this case — and the options rewrite at `showDialog:236` had already forced the choice to
    `None`. Two independent reasons the recorded cell is silent about the same field, and
    only one of them is in `Scaler.java`. The reference's `roi` group carries the odd-width
    and non-reciprocal factors that do separate them.
    """
    both = {}
    for row in REF:
        if row["group"] != "scale" or row["xscale"] != "0.5" or row["yscale"] != "0.5":
            continue
        both.setdefault(row["specimen"], {})[row["method"]] = row["out_md5"]
    agreeing = [n for n, m in both.items()
                if m.get("None") == m.get("Bilinear") and m.get("None") != "-"]
    # Every specimen but the two degenerate ones, which throw rather than answering — and
    # **`rgb`, which disagrees for a reason that is not interpolation at all**:
    # `ColorProcessor`'s bilinear arm packs its result under a forced `0xff000000`
    # (`:969`), so the `0x00FFFFFF` pixel in that specimen comes back opaque while the
    # nearest-neighbour arm copies the packed int alpha and all. That is
    # `_interpolated_pixels`' own recorded finding, arriving through a second door.
    assert set(agreeing) == set(scs.SPECIMENS) - {"row8", "col8", "rgb"}
    assert both["rgb"]["None"] != both["rgb"]["Bilinear"]
    # And a factor that is not a reciprocal integer does separate them, so the table is not
    # blind to the choice everywhere.
    separated = [r for r in REF if r["group"] == "roi" and r["method"] == "Bilinear"]
    assert separated
    nearest = {(r["specimen"], r["roi"], r["xscale"], r["yscale"]): r["out_md5"]
               for r in REF if r["group"] == "roi" and r["method"] == "None"}
    assert any(nearest[(r["specimen"], r["roi"], r["xscale"], r["yscale"])] != r["out_md5"]
               for r in separated)


def test_the_rounding_boundary_is_reachable_from_this_table():
    """Is there a pixel in the committed table whose bilinear value lands on exactly `.5`?

    Run rather than asserted, because a table where the answer is *no* is a table that
    cannot grade `(int)(v+0.5)` against `Math.round(v)` — and the honest thing is to say so
    in the count rather than to keep a green test that tests nothing. `row8` and `col8` are
    excluded because ij1 does not reach the gather on them either: it throws.
    """
    halves = 0
    for row in PIXEL_ROWS:
        if row["method"] != "Bilinear" or int(row["bits"]) not in (8, 16):
            continue
        plane = _plane(row)
        if plane.width == 1 or plane.height == 1:
            continue
        args = _args(row)
        x, y, w, h = image_processor.set_roi(plane, args["rect"])
        if w == 0 or h == 0:
            continue
        xs = (np.arange(x, x + w, dtype=np.float64) - (x + w / 2.0)) / args["x_scale"] \
            + (x + w / 2.0)
        ys = (np.arange(y, y + h, dtype=np.float64) - (y + h / 2.0)) / args["y_scale"] \
            + (y + h / 2.0)
        xs = np.clip(xs, 0.0, plane.width - 1.001)
        ys = np.clip(ys, 0.0, plane.height - 1.001)
        values = image_processor._interpolated_pixels(plane, xs, ys)
        halves += int(np.count_nonzero(np.modf(np.asarray(values, np.float64))[0] == 0.5))
    # **It is reachable**, so the two roundings are separable on this evidence and the
    # transcription's `np.trunc(values + 0.5)` is graded rather than assumed. The number is
    # derived here rather than pinned, because it moves with the specimens.
    assert halves > 0


def test_the_unclamped_truncation_is_what_the_range_test_reads():
    """`ysi = (int)ys` before the clamp, `index2 = width*(int)ys` after it (`:947-952`).

    Two statements, three lines apart, one of which the `checkCoordinates` test reads and
    the other of which the nearest-neighbour read uses. A transcription that clamped first
    and tested the clamped value would stop filling the rows above and below the image.
    """
    moved = 0
    for row in PIXEL_ROWS:
        if row["method"] != "None":
            continue
        plane = _plane(row)
        args = _args(row)
        if not (args["x_scale"] < 1.0 or args["y_scale"] < 1.0):
            continue
        x, y, w, h = image_processor.set_roi(plane, args["rect"])
        if w == 0 or h == 0:
            continue
        y_center = y + h / 2.0
        ys = (np.arange(y, y + h, dtype=np.float64) - y_center) / args["y_scale"] + y_center
        unclamped = np.trunc(ys).astype(np.int64)
        clamped = np.trunc(np.where(ys < 0.0, 0.0,
                                    np.where(ys >= plane.height - 1.0,
                                             plane.height - 1.001, ys))).astype(np.int64)
        if not np.array_equal(unclamped < y, clamped < y):
            moved += 1
        elif not np.array_equal(unclamped > y + h - 1, clamped > y + h - 1):
            moved += 1
    assert moved > 0, ("no row of the committed table separates the clamped truncation "
                       "from the unclamped one, so `:948` is unmeasured here")


# ---------------------------------------------------------------------------
# 3. The fork, the crash and the named absences
# ---------------------------------------------------------------------------

def test_the_row_is_registered_and_it_is_built():
    """One label, from `Menus.java:184` and not from `IJ_Props.txt`.

    And the trailing space matters: `Edit ▸ Selection ▸ Scale... ` is `ij.plugin.RoiScaler`
    and ij1 disambiguates the pair with a trailing space on the selection one. A module that
    claimed the wrong spelling would register a second command on a label another module
    already owns, and `executer._claim` would say so.
    """
    assert tuple(scaler.MENU_ROWS) == ("Scale...",)
    assert scaler.MENU_ROWS["Scale..."] == ""
    assert scaler.MENU_COMMAND is scaler.Scaler
    factory, argument = executer.COMMANDS["Scale..."]
    assert factory is scaler.Scaler and argument == ""
    assert executer.is_built(factory, "Scale...")
    # The neighbour, which is a different class on a label one space longer.
    assert executer.COMMANDS["Scale... "][0] is not scaler.Scaler


def test_a_plug_in_is_dispatched_by_run_and_this_class_declares_no_setup():
    """`executer.is_filter` is `hasattr(plugin, "setup")` (`:189-209`).

    `ij.plugin.Scaler implements PlugIn` (`:13`), so a stray `setup` on this class would
    route the row into `PlugInFilterRunner` and give it a *Process Stack?* box it does not
    have — it asks its own `Process entire stack` question at `:319` instead.
    """
    assert not executer.is_filter(scaler.Scaler())
    assert not hasattr(scaler.Scaler, "setup")


def test_the_macro_arm_is_given_none_where_a_click_opens_on_bilinear():
    """`showDialog:235-236`, the options rewrite — the module docstring's first finding.

    Measured, in the `dialog/empty` row: a run whose options string names no interpolation
    comes back with `interpolationMethod=0` while `staticInterpolationMethod` is still `1`.
    The widget's own default and the value read out of it disagree by construction.
    """
    empty = _bundle_of("dialog", "empty")
    assert empty["interpolationMethod"] == 0.0
    assert empty["staticInterpolationMethod"] == 1.0
    assert scaler._statics()["staticInterpolationMethod"] == image_processor.BILINEAR
    # ` interpolate` is rewritten to ` interpolation=Bilinear` instead of being ignored,
    # which is the macro spelling ij1's own Recorder used to emit.
    assert _bundle_of("dialog", "interpolate")["interpolationMethod"] == 1.0
    # And an explicit key is honoured, so the injection is a default and not an override.
    assert _bundle_of("dialog", "bicubic")["interpolationMethod"] == 2.0


def _bundle_of(group: str, state: str) -> dict:
    rows = [r for r in REF if r["group"] == group and r["state"] == state]
    assert len(rows) == 1, f"{group}/{state} is not one row"
    return scs._bundle(rows[0]["value"])


def test_a_height_of_zero_is_repaired_from_the_width_rather_than_refused():
    """`:340-341`, and the `IJ.error("Scaler", "Width or height is 0")` it steps around.

    The `zeroheight` case sends `width=10 height=0`, which is exactly the input the error at
    `:345` names — and the branch above it has already replaced the zero with
    `round(10 * r.height/r.width)`. So the refusal is reachable only when **both** are zero
    or when the surviving one is, which no `width=`/`height=` pair with a non-zero width can
    produce. The reference's `note` is `-` on that row, which is `IJ.getErrorMessage()`
    saying nothing was reported.
    """
    zero = _bundle_of("dialog", "zeroheight")
    assert zero["returned"] == "true"
    assert zero["newWidth"] == 10.0 and zero["newHeight"] == 7.0
    assert [r for r in REF if r["group"] == "dialog"
            and r["state"] == "zeroheight"][0]["note"] == "-"


def test_the_statics_are_the_dialogs_memory_and_the_size_is_two_of_them():
    """`:18` — `static int newWidth, newHeight`, a pixel count kept between clicks.

    The `statics` group is the nine field initialisers as ij1 holds them before anything has
    run, and `scaler._statics()` is the Python side of the same nine. This is what stops a
    transcription inventing a default; `_reset_statics` is what stops the *survey* measuring
    the order its cases happen to run in.
    """
    measured = {r["state"]: r["value"] for r in REF if r["group"] == "statics"}
    scaler._reset_statics()
    mine = scaler._statics()
    assert set(measured) == set(mine)
    for name, value in measured.items():
        got = mine[name]
        assert (("true" if got else "false") if isinstance(got, bool) else str(got)) == value
    assert measured["newWidth"] == measured["newHeight"] == "0"
    # And they are written on every run, so the second click opens on the first one's size.
    assert _bundle_of("dialog", "empty")["newWidth"] == 12.0


def test_a_one_pixel_image_crashes_ij1_and_the_port_refuses_or_crashes_on_the_same_rows():
    """`ImageProcessor.scale` has no `resizeLinearly` and no bounds check.

    36 rows of the committed reference are `ArrayIndexOutOfBoundsException`, and every one
    of them is `row8` or `col8` with an interpolation other than `None` — the input
    `Scaler.run:51-54` steers away from by forcing `NONE` when the image is one pixel wide
    or high **and** no new window is wanted. That guard is a crash guard, not a quality
    choice, and this is the measurement that says so.

    PyFiji answers `IndexError` where ij1 answers `ArrayIndexOutOfBoundsException`, and
    `NotTranscribed` on the `Bicubic` half because the gather is absent — two vocabularies
    for one fact, which is why `note` is outside `RESULT_COLUMNS`. What has content is that
    the two *sets of rows with no answer* are the same set.
    """
    threw = [r for r in REF if r["outcome"] == "THREW"]
    assert len(threw) == 36
    assert {r["specimen"] for r in threw} == {"row8", "col8"}
    assert "None" not in {r["method"] for r in threw}
    for row in threw:
        with pytest.raises((IndexError, NotTranscribed)):
            image_processor.scale(_plane(row), **_args(row))
    # And the same specimens at `None` come back with an answer on both sides.
    for row in REF:
        if row["specimen"] in ("row8", "col8") and row["method"] == "None" \
                and row["group"] == "scale":
            assert row["outcome"] == "OK"
            got = image_processor.scale(_plane(row), **_args(row))
            assert scs.digest(got.pixels) == row["out_md5"]


def test_bicubic_refuses_by_the_same_two_citations_image_processor_resize_refuses_by():
    """The one interpolation this port has no gather for, at its second call site.

    `resize` already refused it (`getBicubicInterpolatedPixel:2032-2048` and, for RGB,
    `filterRGB(RGB_RESIZE)`); `scale` refuses the same absence through `RGB_SCALE:760`.
    81 rows of the committed reference are ij1 answering where PyFiji does not, and they are
    committed so that whoever builds the gather has the evidence already measured.
    """
    refused = [r for r in REF if scs.pyfiji_row(r)["outcome"] == "REFUSED"]
    # **81, and 80 of them are one absence.** The eighty-first is `dialog/rgbfill`, which is
    # the *other* refusal this module carries — see
    # `test_fill_with_background_is_reachable_from_a_macro_that_names_the_box`.
    assert len(refused) == 81
    assert {r["method"] for r in refused} == {"Bicubic", "-"}
    assert len([r for r in refused if r["method"] == "Bicubic"]) == 80
    # **`bicubic` on the static door is NOT refused**, and that is the shape of the absence:
    # `Scaler.resize` goes through `resize(w,h,averageWhenDownsizing)` with the static
    # `averageWhenDownsizing` still `true`, so a bicubic *downsize* takes
    # `float_processor.downsize` and `image_processor.cubic`, both of which are here. It is
    # the upsizing gather that is missing.
    assert [r for r in REF if r["group"] == "newstack"
            and r["state"] == "bicubic"][0]["outcome"] == "OK"
    grey = next(r for r in refused if r["specimen"] == "plain8" and r["group"] == "scale")
    with pytest.raises(NotTranscribed) as excinfo:
        image_processor.scale(_plane(grey), **_args(grey))
    assert "getBicubicInterpolatedPixel:2032-2048" in str(excinfo.value)
    rgb = Plane(scs.build("rgb"), image_plus.COLOR_RGB)
    with pytest.raises(NotTranscribed) as rgbinfo:
        image_processor.scale(rgb, 0.5, 0.5, None, image_processor.BICUBIC)
    assert "RGB_SCALE" in str(rgbinfo.value)


def test_scaling_a_stack_in_place_downgrades_bicubic_to_bilinear():
    """`StackProcessor.process:54` is `setInterpolate(getInterpolate())`, not the method.

    `getInterpolate` is a **boolean** and `setInterpolate(true)` resolves it back to
    `useBicubic?BICUBIC:BILINEAR` (`ImageProcessor.java:990-996`), with `useBicubic` false
    because its only writer in the pinned tree is the macro function `setOption`
    (`Functions.java:4757`). So a user who chooses *Bicubic*, unticks *Create new window*
    and leaves *Process entire stack* ticked gets a bilinear scale and is not told.

    The `interp` group measures the round trip and the `stackscale` group measures the
    pixels it produces: the `Bicubic` and `Bilinear` rows carry the **same** digest, and the
    `None` row carries a different one.
    """
    interp = {r["method"]: (r["value"], r["note"]) for r in REF if r["group"] == "interp"}
    assert interp["None"] == ("0:None", "kept")
    assert interp["Bilinear"] == ("1:Bilinear", "kept")
    assert interp["Bicubic"] == ("1:Bilinear", "downgraded")
    # **The `roi` half of the group, because the other half cannot see it.** The whole-image
    # rows scale by `0.5`, where every source coordinate is an exact pixel and all three
    # methods agree — `test_a_half_scale_cannot_tell_the_interpolations_apart` is that
    # finding, and it is why this group has a second block at `2.0` on a selection.
    flat = {r["method"]: r["out_md5"] for r in REF
            if r["group"] == "stackscale" and r["roi"] == "-"}
    assert flat["None"] == flat["Bilinear"] == flat["Bicubic"]
    stack = {r["method"]: r["out_md5"] for r in REF
             if r["group"] == "stackscale" and r["roi"] == "inner"}
    assert stack["Bicubic"] == stack["Bilinear"] != stack["None"]
    # PyFiji reaches the same answer through the same door rather than by special-casing:
    # `StackProcessor.scale` is what applies the downgrade, and `image_processor.scale`
    # would have refused `BICUBIC` outright if it had been passed through.
    imp = scs._image("plain8", 3, "inner")
    from pyfiji.ij1 import image_stack
    stacked = image_stack.stack_of(imp)
    stack_processor.StackProcessor(stacked, imp.processor()).scale(
        2.0, 2.0, 7.0, scs.ROIS["inner"], image_processor.BICUBIC)
    assert scs.digest(stacked.get_processor(1).pixels) == stack["Bicubic"]


def test_fill_with_background_is_reachable_from_a_macro_that_names_the_box():
    """`showDialog:382-388` — `Toolbar.getBackgroundColor()` and `getBestIndex(Color)`.

    **`docs/wayfinder/the-macro-fork.md`'s *"every checkbox reads false"* is about an
    ABSENT key, and this is the row that says so.** `getNextBoolean` discards the widget's
    own state and answers `isMatch(macroOptions, key+" ")` (`GenericDialog.java:1340-1354`),
    so a checkbox whose macro key *is* in the options string reads **true** — and this box's
    key is `fill`, the first word of *Fill with background color*, lowercased
    (`Macro.trimKey`). The `rgbfill` case sends exactly that token and ij1 comes back with
    `fillWithBackground=true`.

    So the refusal is reachable, it is reached once in 420 rows, and the reference is what
    proves both halves: 15 dialog cases where the box reads false because the key is absent,
    and one where it does not. PyFiji answers `REFUSED` on that row, which is why it is the
    eighty-first of `--compare`'s 81.
    """
    bundles = {r["state"]: scs._bundle(r["value"]) for r in REF if r["group"] == "dialog"}
    ticked = {s for s, b in bundles.items() if b["fillWithBackground"] == "true"}
    assert ticked == {"rgbfill"}
    for state, bundle in bundles.items():
        if state not in ticked:
            assert bundle["bgValue"] == 0.0, state
    # The sixteenth is ij1 answering where PyFiji does not, and the sentence names both
    # methods rather than the field it would have set.
    imp = scs._image("rgb", 1)
    instance = scaler.Scaler()
    instance.imp = imp
    from pyfiji.ij1 import macro
    scaler._reset_statics()
    macro.set_options(scs.DIALOG_CASES["rgbfill"]["options"])
    try:
        with pytest.raises(NotTranscribed) as excinfo:
            instance._show_dialog(imp.processor(), None)
    finally:
        macro.set_options(None)
        scaler._reset_statics()
    assert "Toolbar.getBackgroundColor" in str(excinfo.value)
    assert "getBestIndex" in str(excinfo.value)


def test_the_two_doors_answer_differently_at_the_same_numbers():
    """`Create new window` is the whole fork, and the reference measures both sides.

    `row/single` scales `plain8` in place at 0.5 and leaves a 24x16 image; `newstack/half`
    asks the static door for the same factors and gets a **12x8** image. Same class, same
    scale, two different pictures — and the second is the one a click at ij1's own defaults
    produces, because `docs/wayfinder/recorded-defaults.md:108` shows the Recorder emitting
    `create`.
    """
    in_place = _bundle_of("row", "single")
    new_image = _bundle_of("newstack", "half")
    assert (in_place["w"], in_place["h"]) == (24.0, 16.0)
    assert (new_image["w"], new_image["h"]) == (12.0, 8.0)
    assert in_place["windows"] == new_image.get("windows", "1>1")
    # The in-place arm clears the selection (`:210`) and the recorded cell's
    # `img.roi=0:32,32,16,16>none` is that line; the new-window arm leaves it alone.
    assert _bundle_of("row", "roi")["roi"] == "none"
    # `title` is `Untitled` on the static door because `showDialog` never ran to replace the
    # field initialiser (`:29`), which is how a scripted `imp.resize(...)` names its output.
    assert new_image["title"] == "Untitled"
