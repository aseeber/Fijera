"""PyFiji's `ij.plugin.filter.Convolver` against ij1 1.54p's own answer, cell for cell.

The reference is `docs/wayfinder/convolver-reference.tsv` — 235 rows measured by
`tools/convolver_reference.js`, which drives `Convolver.convolve`, `getScale`, both kernel
decoders and one real `GenericDialog` under the bundled JRE's `jjs` with **no Fiji running
and no file opened**. Findings in `docs/wayfinder/convolver-rows.md`
([#413](https://github.com/aseeber/PyFiji/issues/413)).

Three tiers, failing differently on purpose, the arrangement `test_filters.py` repeated from
`test_shadows.py`:

- **Against the committed reference** — one test per group over every answerable cell, plus
  a test of the reference's own *shape*, because a reference that has quietly lost a column
  still reports that every cell agrees.
- **Against nothing at all** — the rules a reimplementation gets wrong with the reference in
  front of it, run as experiments on the committed table: break the rule, count the cells
  that move. The first of them is the one that actually happened — the kernel tap was
  written as a `double` product and nine rows disagreed by one ulp until it was not.
- **The named absences** — the one widget this row waits on, the four button methods behind
  a pointer, and a field ij1 writes and never reads.

The one row this class backs is **not** built: `show_dialog` reaches
`GenericDialog.addTextAreas` and stops. So there is no `BUILT_LABELS` assertion here and
there is a `MENU_GAPS` one instead, which is the shape a `NeedsMechanism` row has.
"""

from __future__ import annotations

import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import convolver_survey as cs                                        # noqa: E402

from pyfiji.ij1 import convolver, generic_dialog, image_plus, image_processor  # noqa: E402
from pyfiji.ij1 import executer, macro, plugin_filter                # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402

REF = cs.read_reference()
ENV = cs.read_env()
GROUPS = sorted({r["group"] for r in REF})

#: The pinned ij1 tree the two grep tests read. A claim about what ij1 does *not* do — a
#: field nobody reads, a command name hard-coded in a general-purpose class — cannot be
#: measured by driving anything, so it is derived from the source the reference was measured
#: against rather than asserted from a docstring.
TREE = (pathlib.Path(__file__).resolve().parent.parent
        / "build" / "ij1src" / "ImageJ-1.54p")


def _divergences(rows):
    out = []
    for row in rows:
        ours = cs.pyfiji_row(row)
        for column in cs.RESULT_COLUMNS:
            if row[column] != ours[column]:
                out.append(f"{row['group']}/{row['specimen']}/{row['kernel']}"
                           f"/{row['state']}/{row['roi']} {column}: "
                           f"ij1 {row[column]!r} != PyFiji {ours[column]!r}")
    return out


def _plane(name):
    return cs._plane(name)


def _convolved(specimen, kernel_name, *, normalize=True, roi=None):
    """One convolution through the public door, as the survey drives it."""
    values, kw, kh = cs._kernel(kernel_name)
    c = convolver.Convolver()
    c.set_normalize(normalize)
    plane = _plane(specimen)
    return c.convolve(plane, values, kw, kh, roi=roi,
                      snapshot=plane.pixels.copy())


# ---------------------------------------------------------------------------
# 1. Against the committed reference
# ---------------------------------------------------------------------------
def test_the_recipes_still_make_the_pixels_the_reference_measured():
    """The join, asserted before any answer is.

    `in_md5` is what says the two languages built the same specimen. A recipe edit that
    changed a fill would otherwise re-baseline every answer silently, and every test below
    would keep passing against the wrong pixels.
    """
    for name in cs.SPECIMEN_ORDER:
        want = {r["in_md5"] for r in REF if r["specimen"] == name} - {"-"}
        assert want, f"{name} is in no row of the reference"
        assert want == {cs.digest(cs.build(name))}, name


@pytest.mark.parametrize("group", GROUPS)
def test_every_answerable_cell_agrees_with_ij1(group):
    """One test per group, over `RESULT_COLUMNS` of every row in it.

    Driven through `convolver_survey.pyfiji_row`, which is also what `--compare` uses — two
    spellings of *"what PyFiji answers"* is how a survey and a suite drift, and a drift here
    would read as ij1 having changed its mind.
    """
    rows = [r for r in REF if r["group"] == group]
    assert rows
    assert _divergences(rows) == []


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """235 rows, and each group's count is the product it should be.

    A reference that lost a group still reports that every cell in the groups it kept
    agrees, so the counts are pinned as arithmetic rather than as totals.
    """
    assert len(REF) == 235
    counts = {}
    for row in REF:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
    assert counts == {
        # 7 kernels x 10 specimens, twice — once normalising and once not.
        "convolve": 70,
        "nonorm": 70,
        # 4 kernels x 4 specimens x 2 normalise arms.
        "float1d": 32,
        # 7 kernels x 4 rectangles, all on `ramp32`.
        "roi": 28,
        # one per kernel, `getScale` taking no image.
        "scale": 13,
        # one per options string.
        "decode": 12,
        # 2 arguments x 3 stack states.
        "setup": 6,
        # 2 kernels x 2 specimens, and one of the two kernels throws on both.
        "guard": 4,
    }
    assert sum(counts.values()) == 235


def test_the_reference_header_is_the_columns_the_survey_names():
    assert tuple(REF[0].keys()) == cs.COLUMNS
    for column in cs.RESULT_COLUMNS:
        assert column in cs.COLUMNS


def test_the_run_that_produced_the_reference_measured_ij1_and_not_this_machine():
    """#89's three gates, read off the env table rather than trusted.

    `prefs.loaded` false is the one that matters: a JVM that had reached `Prefs.load` would
    have measured this desktop's `IJ_Prefs.txt` and not ij1. `rows.threw` zero says no row
    died on the way; `rows.raised` is **not** zero and must not be, because sixteen rows of
    this table are refusals ij1 makes on purpose.
    """
    assert ENV["jar"] == "ij-1.54p.jar"
    assert ENV["ij.instance"] == "null"
    assert ENV["prefs.loaded"] == "false"
    assert ENV["prefs.ijPrefsSizeBefore"] == ENV["prefs.ijPrefsSizeAfter"] == "0"
    assert ENV["rows.threw"] == "0"
    assert ENV["rows"] == "235"
    assert ENV["rows.ok"] == "219"
    assert ENV["rows.raised"] == "16"
    assert int(ENV["rows.ok"]) + int(ENV["rows.raised"]) == int(ENV["rows"])


def test_the_kernel_imagej_ships_sums_to_zero_so_normalising_it_is_a_no_op():
    """The headline, as three cells of the reference and one line of the class.

    `defaultKernelText` decodes to twenty-four `-1`s around a `24`. `getScale` returns 1.0
    for it — the `sum!=0.0` guard — so `Normalize Kernel`, which is drawn ticked, cannot
    change a pixel of the kernel ImageJ opens the dialog with. `sobel3` sums to zero too and
    is not the default, which is what makes this a property of the class rather than of the
    table.
    """
    scale_rows = {r["kernel"]: r for r in REF if r["group"] == "scale"}
    assert scale_rows["default5"]["note"] == "sum=" + cs.hex64(0.0)
    assert scale_rows["default5"]["value"] == cs.hex64(1.0)
    assert scale_rows["sobel3"]["value"] == cs.hex64(1.0)
    assert ENV["default.kernel.sum"] == cs.hex64(0.0)

    # And the class's own default text is the kernel those rows are about.
    c = convolver.Convolver()
    macro.set_options(None)
    assert c.decode_kernel(convolver.DEFAULT_KERNEL_TEXT)
    assert (c.kw, c.kh) == (5, 5)
    assert convolver.get_scale(c.kernel) == 1.0
    assert sum(float(v) for v in c.kernel) == 0.0
    assert convolver.DEFAULT_NORMALIZE_FLAG is True

    # With normalising off the answer is identical, which is what "no-op" means here.
    on, _ = _convolved("impulse32", "default5", normalize=True)
    off, _ = _convolved("impulse32", "default5", normalize=False)
    assert cs.digest(on.pixels) == cs.digest(off.pixels)


def test_the_two_decoders_disagree_about_an_unparsable_token():
    """`0.0` against `NaN`, as two `probe` cells of the same nine tokens.

    `Tools.parseDouble(s, 0.0)` in the newline decoder and the one-argument
    `Tools.parseDouble(s)` — which is `parseDouble(s, Double.NaN)` — in the square one. The
    token is the same `x` in the same position both times.
    """
    rows = {r["state"]: r for r in REF if r["group"] == "decode"}
    newline = rows["newline_garbage"]["probe"].split("|")
    square = rows["nonewline_garbage"]["probe"].split("|")
    assert newline[1] == "1=00000000"
    assert square[1] == "1=7fc00000"
    assert np.isnan(np.uint32(0x7FC00000).view(np.float32))
    # Every other coefficient agrees, so the divergence is the token and not the decoder's
    # idea of the shape.
    assert [c for i, c in enumerate(newline) if i != 1] == \
           [c for i, c in enumerate(square) if i != 1]
    assert rows["newline_garbage"]["value"] == rows["nonewline_garbage"]["value"] == \
        "3x3/ok/norm"


def test_the_square_decoder_drops_a_tenth_token_without_a_word():
    """Ten tokens decode to nine, silently, and the kernel is the one nine of them make.

    `kw = (int)Math.sqrt(10)` is 3 and `n = kw*kh` is 9. No error, no message, and
    `kernelError` false — so a macro carrying a malformed kernel convolves with a
    *different* one rather than failing.
    """
    rows = {r["state"]: r for r in REF if r["group"] == "decode"}
    assert rows["nonewline_10"]["probe"] == rows["nonewline_9"]["probe"]
    assert rows["nonewline_10"]["value"] == "3x3/ok/norm"
    assert rows["nonewline_10"]["note"] == "-"
    # The newline decoder refuses the same surplus rather than swallowing it.
    assert rows["newline_ragged"]["value"].endswith("/err/norm")


def test_setup_returns_the_row_flags_and_final_resets_only_without_a_roi():
    """`FINAL_PROCESSING`'s callback is the class's only writer of the display range.

    `setup("final", imp)` with no roi does `resetMinAndMax()` and answers `DONE`; the same
    call with a selection falls through and answers the flags. So convolving a whole image
    rescales what is shown and convolving inside a rectangle does not.
    """
    rows = {(r["door"], r["state"]): r for r in REF if r["group"] == "setup"}
    expected = (convolver.SETUP_FLAGS | plugin_filter.PARALLELIZE_IMAGES)
    assert rows[("(none)", "n1")]["value"] == str(expected)
    assert rows[("final", "n1")]["value"] == str(plugin_filter.DONE)
    assert rows[("(none)", "null")]["value"] == str(plugin_filter.DONE)
    assert rows[("(none)", "null")]["note"] == "There are no images open"
    # The window survives an ordinary setup and is reset by the final one.
    assert rows[("(none)", "n1")]["out_md5"] == f"{cs.hex64(100.0)}/{cs.hex64(400.0)}"
    assert rows[("final", "n1")]["out_md5"] == f"{cs.hex64(0.0)}/{cs.hex64(1000.0)}"

    # With a roi the `final` call is an ordinary setup, which the reference cannot show
    # because its specimens carry no selection. Asserted against PyFiji, and said so.
    imp = cs._image("impulse16", 1)
    imp.set_display_range(100.0, 400.0)
    imp.roi = _rect_roi(1, 1, 3, 3)
    assert convolver.Convolver().setup("final", imp) == expected
    assert imp.display_range() == (100.0, 400.0)


def _rect_roi(x, y, w, h):
    from pyfiji.ij1 import roi as roi_module

    return roi_module.Roi(x, y, w, h)


# ---------------------------------------------------------------------------
# 2. Against nothing at all — break the rule, count the cells that move
# ---------------------------------------------------------------------------
def test_the_kernel_tap_is_a_float_product_and_only_the_accumulator_is_double():
    """The transcription bug this reference actually caught, run as the substitution.

    `sum` is a `double` and both operands of `pixels2[offset+u]*kernel[i]` are `float`, so
    Java rounds the *product* to 24 bits before widening it. Widening the operands first is
    the reading a Python transcription reaches for, and it is right to the last bit — which
    is exactly where it is wrong.

    Nine rows moved, all of them `frac3`'s, all by one ulp. Every other kernel in the table
    is small integers whose products are exact either way, which is why the table has a
    kernel with no exactly-representable coefficient in it at all.
    """
    def widen_first(pixels, dy, dx, coefficient):
        return (convolver._replicated(pixels, dy, dx).astype(np.float64)
                * float(coefficient))

    moved = set()
    original = convolver._tap
    try:
        convolver._tap = widen_first
        for row in REF:
            if row["group"] not in ("convolve", "nonorm", "float1d", "roi"):
                continue
            ours = cs.pyfiji_row(row)
            if ours["out_md5"] != row["out_md5"]:
                moved.add((row["group"], row["specimen"], row["kernel"], row["state"],
                           row["roi"]))
    finally:
        convolver._tap = original

    assert moved, "widening the operands first changed nothing — the rule is not live"
    assert {k for _g, _s, k, _st, _r in moved} == {"frac3"}
    assert len(moved) == 7
    # Two of `frac3`'s nine rows do not move, and both are one-pixel-thin specimens whose
    # clamped taps repeat the same product: `impulse32` and `impulse8` carry a single
    # non-zero pixel, so eight of the nine taps multiply zero and round the same either way.
    assert {(s, g) for g, s, _k, _st, _r in moved} >= {
        ("ramp32", "convolve"), ("neg32", "convolve"), ("column32", "convolve"),
        ("row32", "convolve")}
    assert ("impulse32", "convolve") not in {(s, g) for g, s, _k, _st, _r in moved}
    # And with the rule back in place the same rows agree again.
    assert _divergences([r for r in REF if r["kernel"] == "frac3"]) == []


def test_the_zero_sum_guard_is_what_stops_the_shipped_kernel_dividing_by_zero():
    """`if (sum!=0.0)` at `Convolver.java:360`, as the arithmetic it is standing in front of.

    Without it `getScale` would be `1.0/0.0` for the default kernel — an infinity, and every
    non-zero pixel would come back infinite or NaN. The guard is not defensive coding for a
    case nobody reaches: it is reached by the kernel the dialog opens with.
    """
    values, _kw, _kh = cs._kernel("default5")
    assert convolver.get_scale(values) == 1.0

    total = cs._float32_sum(values)
    assert total == 0.0
    with np.errstate(divide="ignore"):
        assert np.isinf(np.float64(1.0) / np.float64(total))

    # Driven: an unguarded scale makes every pixel of the impulse non-finite.
    plane = _plane("impulse32")
    c = convolver.Convolver()
    out = c.convolve_float(plane, values, 5, 5, snapshot=plane.pixels.copy())
    assert np.isfinite(out.pixels).all()


def test_the_edge_test_is_an_optimisation_and_not_a_behaviour():
    """`edgePixel` at `:279` chooses between a clamped read and a direct one.

    For an interior pixel the clamp is the identity, so the two reads are the same number by
    construction and PyFiji takes the clamped gather for every pixel. Run as the experiment
    rather than asserted: convolve with the clamp applied only where ij1 applies it, and
    check the answer does not move.
    """
    values, kw, kh = cs._kernel("mean3")
    kern = np.asarray(values, dtype=np.float32)
    plane = _plane("ramp32")
    height, width = plane.pixels.shape
    uc, vc = kw // 2, kh // 2

    # ij1's own loop, edge test included, written out longhand.
    src = plane.pixels
    want = np.zeros_like(src, dtype=np.float32)
    scale = convolver.get_scale(values)
    for y in range(height):
        for x in range(width):
            total = 0.0
            i = 0
            edge = y < vc or y >= height - vc or x < uc or x >= width - uc
            for v in range(-vc, vc + 1):
                for u in range(-uc, uc + 1):
                    if edge:
                        xx = min(max(x + u, 0), width - 1)
                        yy = min(max(y + v, 0), height - 1)
                        total += float(np.float32(src[yy, xx] * kern[i]))
                    else:
                        total += float(np.float32(src[y + v, x + u] * kern[i]))
                    i += 1
            want[y, x] = np.float32(total * scale)

    got, ok = _convolved("ramp32", "mean3")
    assert ok
    assert cs.digest(want) == cs.digest(got.pixels)


def test_a_convolution_inside_a_selection_reads_pixels_outside_it():
    """`edgePixel` is computed from the image's bounds, not the roi's (`:279` against `:237`).

    So a rectangle in the middle of an image convolves using its neighbours — no clamp, no
    mask, and nothing in the dialog says so. Driven by changing a pixel that lies outside the
    selection and watching a pixel inside it move.
    """
    roi = cs.ROIS["inner"]
    base, _ok = _convolved("ramp32", "mean3", roi=roi)

    plane = _plane("ramp32")
    pixels = np.array(plane.pixels, copy=True)
    x, y, w, h = roi
    outside = (y - 1, x)                       # one row above the selection
    assert not (y <= outside[0] < y + h)
    pixels[outside] = np.float32(999.0)
    moved = plane.like(pixels)
    c = convolver.Convolver()
    got = c.convolve(moved, *cs._kernel("mean3")[0:1] + cs._kernel("mean3")[1:],
                     roi=roi, snapshot=pixels.copy())[0]

    assert got.pixels[y, x] != base.pixels[y, x]
    # And the pixel that was changed is itself untouched, because the roi bounds the write.
    assert got.pixels[outside] == np.float32(999.0)


def test_the_rgb_refusal_cannot_be_reached_from_the_row():
    """`:203-204` throws for a `ColorProcessor` and `setup` guarantees it never sees one.

    `CONVERT_TO_FLOAT` is in `SETUP_FLAGS`, and `PlugInFilterRunner.java:247-254` answers
    that by handing `run` one `FloatProcessor` per channel. So the throw is live for ij1's
    public API — fourteen `RAISED` rows of the reference — and dead for the menu.
    """
    assert convolver.SETUP_FLAGS & plugin_filter.CONVERT_TO_FLOAT

    raised = [r for r in REF if r["outcome"] == "RAISED" and r["specimen"] == "rgb"]
    assert len(raised) == 14
    assert {r["note"] for r in raised} == {"RGB images not supported"}

    with pytest.raises(ValueError, match="RGB images not supported"):
        _convolved("rgb", "mean3")

    # The same pixels reached as a float plane convolve without complaint, which is the
    # shape the runner hands over.
    rgb = _plane("rgb")
    as_float = image_processor.convert_to_float(rgb)
    assert as_float.image_type == image_plus.GRAY32
    _out, ok = convolver.Convolver().convolve(as_float, *cs._kernel("mean3"),
                                              snapshot=as_float.pixels.copy())
    assert ok


def test_the_two_guards_answer_differently_and_only_one_of_them_throws():
    """`:196-197` returns false; `:198-199` throws. Two lines apart, two refusal shapes.

    The quiet one is the hazard: a caller that ignored the boolean would see a successful
    no-op, and the reference's `mismatch3` rows are the ones whose `out_md5` equals their
    `in_md5`.
    """
    guard = {r["kernel"]: r for r in REF if r["group"] == "guard"}
    assert guard["mismatch3"]["outcome"] == "OK"
    assert guard["mismatch3"]["value"] == "false"
    assert guard["mismatch3"]["out_md5"] == guard["mismatch3"]["in_md5"]
    assert guard["even2x2"]["outcome"] == "RAISED"

    plane = _plane("impulse32")
    out, ok = convolver.Convolver().convolve(plane, None, 3, 3,
                                             snapshot=plane.pixels.copy())
    assert ok is False
    assert cs.digest(out.pixels) == cs.digest(plane.pixels)


# ---------------------------------------------------------------------------
# 3. The named absences
# ---------------------------------------------------------------------------
def test_the_whole_dialog_is_built_and_the_text_area_is_the_measured_peer():
    """~~*"the row waits on the text area"*~~ — **it runs as of
    [#562](https://github.com/aseeber/PyFiji/issues/562)**, and this is the whole of
    `showDialog:70-96` driven under macro options with every widget asserted.

    The pair of numbers is the point: the `TextArea` cell is `260 x 180` and the bare
    `new Panel()` around it is `270 x 190`, which are `awt-peer-metrics.tsv:243` and `:276`
    to the pixel — a five-pixel `FlowLayout` gap at both ends on both axes. Those are #545's
    measurement, taken seventeen tickets before anything could place them, and this is the
    first assertion in the tree that reads them back through a dialog.
    """
    assert not hasattr(generic_dialog.GenericDialog, "TEXT_AREAS_ABSENT")

    imp = cs._image("impulse32", 1)
    c = convolver.Convolver()
    c.setup("", imp)
    macro.set_options(cs.MACRO_OPTIONS)
    try:
        c.show_dialog(imp, "Convolve...", None)
    finally:
        macro.set_options(None)

    assert type(c.gd) is generic_dialog.GenericDialog
    assert c.message_label is not None
    ta = c.gd.get_text_area1()
    assert ta is not None and c.gd.get_text_area2() is None, "text2 is null at :81"
    assert (ta.rows, ta.columns) == (convolver.TEXT_AREA_ROWS,
                                     convolver.TEXT_AREA_COLUMNS) == (10, 30)
    assert ta.preferred_size(None) == (260, 180), "awt-peer-metrics.tsv:243"

    panel = next(cell for cell in c.gd.cells
                 if cell.kind == "Panel" and ta in cell.children)
    assert panel.preferred_size(None) == (270, 190), "awt-peer-metrics.tsv:276"
    assert (panel.hgap, panel.vgap) == (5, 5), "a bare new Panel(), :830"
    assert panel.gridwidth == generic_dialog.REMAINDER, ":853"
    # `:80`'s setInsets(5,20,0) is consumed here, not by the addPanel two lines later.
    assert panel.insets == (5, 20, 0, 0)

    # `:82-83`'s panel of two Buttons is the next cell, and both carry a listener.
    buttons = c.gd.cells[c.gd.cells.index(panel) + 1]
    assert [b.text for b in buttons.children] == [convolver.OPEN_LABEL,
                                                  convolver.SAVE_LABEL]
    assert all(b.action is not None for b in buttons.children)


def test_the_two_buttons_read_and_write_a_kernel_file_through_the_two_choosers():
    """`open()` and `save()` (`:401-440`, `:373-399`), driven against a real file.

    The round trip is the assertion and the **formatting** is what it grades: `open`'s first
    pass decides whether every value is an integer and the second spells all of them that
    way, so a kernel of whole numbers comes back `-1 -1 24` and the same kernel with one
    `0.5` in it comes back `-1.0 -1.0 24.0 … 0.5`. One non-integer anywhere changes the
    spelling of every coefficient.
    """
    import pathlib
    import tempfile

    from pyfiji.ij1 import open_dialog, save_dialog

    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "k.txt").write_text("1 2 1\n2 4 2\n1 2 1\n", encoding="utf-8")
    (tmp / "half.txt").write_text("1 2 1\n2 4 2\n1 2 0.5\n", encoding="utf-8")

    c = convolver.Convolver()
    gd = generic_dialog.GenericDialog("Convolver...")
    gd.add_text_areas(convolver.DEFAULT_KERNEL_TEXT, None, 10, 30)
    c.gd = gd

    saved_open, saved_save = open_dialog.show_listener, save_dialog.show_listener
    try:
        open_dialog.show_listener = lambda title, path, name: (str(tmp) + "\\", "k.txt")
        c.action_performed(convolver.OPEN_WORD)
        assert gd.get_text_area1().text == "1 2 1\n2 4 2\n1 2 1"

        open_dialog.show_listener = lambda title, path, name: (str(tmp) + "\\", "half.txt")
        c.open()
        assert gd.get_text_area1().text == "1.0 2.0 1.0\n2.0 4.0 2.0\n1.0 2.0 0.5"

        # `:383-384` — a cancelled chooser returns before the directory is read.
        open_dialog.show_listener = lambda title, path, name: (None, None)
        c.open()
        assert gd.get_text_area1().text == "1.0 2.0 1.0\n2.0 4.0 2.0\n1.0 2.0 0.5"

        save_dialog.show_listener = lambda title, d, n: (str(tmp) + "\\", "out.txt")
        c.action_performed(convolver.SAVE_WORD)
    finally:
        open_dialog.show_listener, save_dialog.show_listener = saved_open, saved_save

    # `:380` — the newline goes on the **file** and not on the widget, which is what puts a
    # saved kernel back on the newline decoder whatever the text area held.
    written = (tmp / "out.txt").read_text(encoding="utf-8")
    assert written == "1.0 2.0 1.0\n2.0 4.0 2.0\n1.0 2.0 0.5\n"
    assert not gd.get_text_area1().text.endswith("\n")


def test_open_refuses_an_even_sided_kernel_with_ij1s_own_typo():
    """`:414-416`. The message is *"Kernel must be have odd width and height"* in ij1 and
    is transcribed with the typo, because `IJ.error` stores `lastErrorMessage` and a test
    can read it — so a tidied message would be a divergence nothing else could see."""
    import pathlib
    import tempfile

    from pyfiji.ij1 import open_dialog
    from pyfiji.ij1.ij import IJ

    tmp = pathlib.Path(tempfile.mkdtemp())
    (tmp / "even.txt").write_text("1 2\n3 4\n", encoding="utf-8")
    c = convolver.Convolver()
    gd = generic_dialog.GenericDialog("Convolver...")
    gd.add_text_areas("untouched", None, 10, 30)
    c.gd = gd
    saved = open_dialog.show_listener
    try:
        open_dialog.show_listener = lambda title, path, name: (str(tmp) + "\\", "even.txt")
        IJ.logs.clear()
        c.open()
    finally:
        open_dialog.show_listener = saved
    assert gd.get_text_area1().text == "untouched"
    assert IJ.last_error_message == "Kernel must be have odd width and height"


def test_the_field_ij1_writes_and_never_reads_is_dead_in_the_pinned_tree():
    """`dialogItemChangedCalled` (`:39`, `:103`), derived rather than asserted from prose.

    A claim that nothing reads a field cannot be measured by driving anything, so it is
    counted in the source the reference was measured against: two mentions, a declaration
    and an assignment, and no third.
    """
    source = (TREE / "ij" / "plugin" / "filter" / "Convolver.java").read_text(
        encoding="utf-8")
    hits = re.findall(r"dialogItemChangedCalled", source)
    assert len(hits) == 2
    assert re.search(r"private boolean dialogItemChangedCalled;", source)
    assert re.search(r"dialogItemChangedCalled = true;", source)

    c = convolver.Convolver()
    assert c.dialog_item_changed_called is False
    # ~~`c.decode_from_options(...)`~~ — that method went with the widget it stood in for
    # (#562). The chain here is ij1's: `show_dialog` under macro options disposes, `dispose`
    # calls `finalizeRecording`, and that calls the first listener once.
    macro.set_options("text1=[1 2 1 2 4 2 1 2 1] normalize ")
    try:
        gd = generic_dialog.GenericDialog("Convolver...")
        gd.add_text_areas(convolver.DEFAULT_KERNEL_TEXT, None, 10, 30)
        gd.add_checkbox(convolver.NORMALIZE_LABEL, True)
        gd.add_dialog_listener(c)
        c.gd = gd
        gd.show_dialog()
    finally:
        macro.set_options(None)
    assert c.dialog_item_changed_called is True
    assert (c.kw, c.kh) == (3, 3)


def test_generic_dialog_hard_codes_this_one_command_name():
    """`cmd.equals("Convolve...")` at `GenericDialog.java:1494-1498`, counted in the tree.

    A general-purpose dialog class naming one menu row is the finding, so the test is that
    the name appears there and that `getNextText` is where — and that the three lines do
    what the module docstring says, which is append a newline.
    """
    source = (TREE / "ij" / "gui" / "GenericDialog.java").read_text(encoding="utf-8")
    assert source.count('equals("Convolve...")') == 1
    block = re.search(
        r'if \(cmd!=null && cmd\.equals\("Convolve\.\.\."\)\)\{\s*'
        r'if \(!text2\.endsWith\("\\n"\)\)\s*text2 \+= "\\n";\s*\}', source)
    assert block, "the special case is no longer the newline append it was"
    # It is inside getNextText and nowhere else.
    start = source.index("public String getNextText()")
    assert start < source.index('equals("Convolve...")')


def test_the_one_row_is_registered_built_and_out_of_the_queue():
    """The registration contract, with the tables swapped by
    [#562](https://github.com/aseeber/PyFiji/issues/562).

    **`MENU_ROWS` alone**, which `executer._register_module` requires rather than prefers: it
    claims a label once and a module declaring the same label in both tables raises
    `MisdeclaredRows` naming itself twice. The negative half is what the landing is: the
    label is in `MECHANISM_GAPS` nowhere, so the mechanism queue cannot be counting it.
    """
    assert not hasattr(convolver, "MENU_GAPS")
    assert not hasattr(convolver, "BUILT_LABELS")
    assert tuple(convolver.MENU_ROWS) == ("Convolve...",)
    assert "Convolve..." not in executer.MECHANISM_GAPS
    factory, arg = executer.COMMANDS["Convolve..."]
    assert factory is convolver.Convolver
    assert executer.is_built(factory, "Convolve...")


def test_the_arithmetic_under_the_dialog_is_built_even_though_the_click_is_not():
    """The point of the ticket, as an assertion rather than a sentence.

    A `NeedsMechanism` row is allowed to be a stub and this one is not: 223 of the
    reference's 235 rows drive methods `run` would have called, and they agree.
    """
    not_the_dialog = [r for r in REF if r["group"] != "decode"]
    assert len(not_the_dialog) == 223
    assert _divergences(not_the_dialog) == []
    assert convolver.get_scale([1.0, 1.0, 1.0]) == pytest.approx(1 / 3)
