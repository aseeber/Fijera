"""`ij1/roi_encoder.py` — the writing half of the ROI blob (#123).

Three tiers, ADR 0017 §6:

* **the committed reference** — 35 blobs ij1 1.54p produced under `jjs`, replayed whole;
* **the round trip** — `decode(encode(roi))` over every arm both halves support, which is
  the check the reference alone cannot make, because a self-consistent wrong format
  passes a byte comparison against itself and fails this;
* **the rules** — the two type numberings in both directions, the arms refused by name,
  and the one asymmetry that is answered wrongly on purpose.

The reference is the load-bearing one and the round trip is the one that would catch a
reference re-measured from PyFiji by mistake.
"""
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from pyfiji.ij1 import roi_decoder, roi_encoder                         # noqa: E402
from pyfiji.ij1.roi import (ANGLE, COMPOSITE, FREELINE, FREEROI, LINE,   # noqa: E402
                            OVAL, POINT, POLYGON, POLYLINE, RECTANGLE, Roi,
                            TRACED_ROI)
from tools import roi_encoder_survey as survey                          # noqa: E402


# ---------------------------------------------------------------------------
# 1. the reference
# ---------------------------------------------------------------------------
def test_every_byte_of_every_blob_agrees_with_ij1():
    """The whole reference, and `hex` is the whole blob.

    An encoder has one observable. No tolerance, no list of header fields somebody
    thought to check: 24 comparable specimens, every byte, plus the ten refusals asserted
    as refusals and the independent witness from #89's TIFF.
    """
    compared, bad = survey.compare()
    assert not bad, "\n".join(bad[:20])
    assert compared >= 80, f"only {compared} cells compared — has the reference shrunk?"


def test_the_references_own_shape_is_asserted_and_not_only_its_cells():
    """A reference that has quietly lost a row still reports *"every cell agrees"*.

    `measuring.md` §3's second rule. The counts pinned here are the ones a re-run must
    reproduce: append, never insert.
    """
    rows = survey._rows()
    assert len(rows) == 35
    groups = {}
    for row in rows:
        groups[row["group"]] = groups.get(row["group"], 0) + 1
    assert groups == {"rect": 14, "oval": 2, "line": 4, "poly": 9, "text": 2,
                      "refused": 4}
    # Every row is a real measurement: the reference script writes THREW into `cls` for a
    # specimen that raised, and a table of those would still have 35 rows.
    assert not [r for r in rows if r["cls"] == "THREW"]
    assert len({r["case"] for r in rows}) == 35


def test_the_comparison_reads_every_recipe_column_the_reference_records():
    """A comparison PyFiji passes cannot be allowed to pass by asking fewer questions.

    #86 and #104 both found that shape in their own instruments. The recipe columns are
    what `build` consumes; if the reference grows one and the survey does not read it, the
    new column is measured and unchecked, which reads as coverage.
    """
    recorded = {c for c in survey._rows()[0] if c.startswith("in_")}
    assert recorded == set(survey.RECIPE_COLUMNS) | {"in_hasstroke", "in_npoints"}, (
        "the reference's in_* columns and roi_encoder_survey.RECIPE_COLUMNS have drifted"
    )


def test_the_environment_table_says_the_sweep_took_ij1_at_its_defaults():
    """Four `Roi` statics land on every ROI ij1's constructor makes.

    `defaultStrokeWidth`, `defaultFillColor`, `defaultGroup` and the ROI colour are all
    settable from commands and all decide bytes — a non-zero default group would put a
    stroke colour on every blob in the table. The env file records what they were; this
    asserts they were ij1's own, so the reference describes ij1 and not this desktop.
    """
    env = dict(line.rstrip("\n").split("\t", 1)
               for line in survey.ENV.read_text(encoding="utf-8").splitlines()[1:])
    assert env["Roi.defaultStrokeWidth"] == "0"
    assert env["Roi.defaultFillColor"] == "-"
    assert env["Roi.defaultGroup"] == "0"
    assert env["RoiEncoder.VERSION"] == "228"
    assert env["threw"] == "0"


# ---------------------------------------------------------------------------
# 2. the round trip
# ---------------------------------------------------------------------------
#: One specimen per arm both halves support. A round trip alone would pass on a
#: self-consistent wrong format, which is why this is the *second* tier and not the first.
ROUND_TRIP = [
    Roi(1, 2, 3, 4, type=RECTANGLE),
    Roi(96, 196, 8, 8, type=RECTANGLE, stroke_color=(0, 255, 0),
        corner_diameter=8, sub_pixel=True, bounds=(96.5, 196.5, 8.0, 8.0)),
    Roi(4, 6, 20, 10, type=RECTANGLE, corner_diameter=6),
    Roi(3, 4, 11, 7, type=OVAL),
    Roi(3, 4, 11, 7, type=OVAL, sub_pixel=True, bounds=(3.5, 4.25, 11.0, 7.0)),
    Roi(2, 3, 19, 28, type=LINE, sub_pixel=True, bounds=(2.0, 3.0, 20.0, 30.0)),
    Roi(3, 3, 19, 29, type=LINE, sub_pixel=True, bounds=(2.5, 3.25, 20.75, 30.5)),
    Roi(10, 5, 20, 20, type=POLYGON, xs=(10, 30, 25, 12), ys=(5, 8, 25, 20)),
    Roi(10, 5, 20, 20, type=FREEROI, xs=(10, 30, 25, 12), ys=(5, 8, 25, 20)),
    Roi(10, 5, 20, 20, type=TRACED_ROI, xs=(10, 30, 25, 12), ys=(5, 8, 25, 20)),
    Roi(10, 5, 21, 21, type=POLYLINE, xs=(10, 30, 25, 12), ys=(5, 8, 25, 20)),
    Roi(10, 5, 21, 21, type=FREELINE, xs=(10, 30, 25, 12), ys=(5, 8, 25, 20)),
    Roi(10, 5, 21, 21, type=ANGLE, xs=(10, 30, 25), ys=(5, 8, 25)),
    Roi(1, 2, 3, 4, type=RECTANGLE, name="spot 7"),
    Roi(1, 2, 30, 40, type=RECTANGLE, stroke_color=(255, 0, 0), fill_color=(0, 0, 255)),
    Roi(5, 5, 5, 5, type=RECTANGLE, properties="kind: spot\n"),
    Roi(5, 5, 5, 5, type=RECTANGLE, group=3),
]


@pytest.mark.parametrize("roi", ROUND_TRIP, ids=lambda r: f"t{r.type}-{r.x},{r.y}")
def test_a_roi_survives_encode_then_decode(roi):
    """`decode(encode(roi))` gives back what went in, field for field.

    The fields compared are every one the two halves both carry. `stroke_width` and
    `scale_stroke_width` are in it because #123 is what made the *decoder* read them —
    a writer cannot round-trip what the reader discarded, so the two arrived together.
    """
    back = roi_decoder.decode(roi_encoder.save_as_byte_array(roi))
    assert back.bounds_rect() == roi.bounds_rect()
    assert back.type == roi.type
    assert back.name == roi.name
    assert back.stroke_color == roi.stroke_color
    assert back.fill_color == roi.fill_color
    assert back.corner_diameter == roi.corner_diameter
    assert back.group == roi.group
    assert back.properties == roi.properties
    assert back.xs == roi.xs and back.ys == roi.ys
    assert back.position == roi.position
    assert (back.channel, back.slice, back.frame) == (roi.channel, roi.slice, roi.frame)


def test_a_stroke_width_survives_both_of_the_two_places_it_is_written():
    """`(int)` at offset 34 and the float in header2, and the decoder prefers the float.

    A writer that put down only one of them passes a round trip through *its own* reader
    and fails ij1's bytes, so both tiers are needed for this one field. 3.5 is the value
    that tells them apart: the short says 3.
    """
    roi = Roi(1, 2, 30, 40, type=RECTANGLE)
    roi.set_stroke_width(3.5)
    assert roi.scale_stroke_width is True          # setStrokeWidth's second effect
    blob = roi_encoder.save_as_byte_array(roi)
    assert roi_decoder._get_short(blob, roi_decoder.STROKE_WIDTH) == 3
    back = roi_decoder.decode(blob)
    assert back.stroke_width == 3.5
    assert back.scale_stroke_width is True


def test_the_two_kinds_of_position_stay_apart_through_the_format():
    """`setPosition(n)` and `setPosition(c,z,t)` erase each other, and header2 gates Z.

    `putHeader2` writes Z as `hasHyperStackPosition() ? getZPosition() : 0` — and
    `getZPosition()` falls back to the flat index, so a ROI at `setPosition(7)` *reports*
    Z as 7 and must still write 0. Reading that condition as `getZPosition()>0` would put
    a 7 in the file and turn a flat position into a Z on the way back.
    """
    flat = Roi(5, 5, 5, 5)
    flat.set_position(7)
    assert flat.z_position() == 7
    back = roi_decoder.decode(roi_encoder.save_as_byte_array(flat))
    assert (back.position, back.channel, back.slice, back.frame) == (7, 0, 0, 0)
    assert back.hyperstack_position is False

    czt = Roi(5, 5, 5, 5)
    czt.set_position(2, 3, 4)
    back2 = roi_decoder.decode(roi_encoder.save_as_byte_array(czt))
    assert (back2.channel, back2.slice, back2.frame) == (2, 3, 4)
    assert back2.position == 0 and back2.hyperstack_position is True


# ---------------------------------------------------------------------------
# 3. the rules
# ---------------------------------------------------------------------------
def test_the_two_type_numberings_are_asserted_in_both_directions():
    """Three values collide at a different meaning, and only one direction is a bijection.

    `roi_decoder._RUNTIME_TYPE` is one-to-one over the polygon family; `_STORED_TYPE` is
    **many-to-one**, because `RoiEncoder.java:110` sends `COMPOSITE` to `rect` and `:112`
    sends everything unrecognised there too. So the encoder's table cannot be derived from
    the decoder's, and this asserts the shape of each rather than that they invert.
    """
    stored = roi_encoder._STORED_TYPE
    assert stored[RECTANGLE] == roi_decoder.STORED_RECT == 1
    assert stored[COMPOSITE] == roi_decoder.STORED_RECT, "the :110 collision"
    assert len(stored) == 11 and len(set(stored.values())) == 10, "many-to-one, by one"

    # Every stored type the decoder knows is produced by the encoder, and lands back on
    # the runtime type it came from — for the ten that are not the collision.
    for stored_type, runtime in roi_decoder._RUNTIME_TYPE.items():
        assert stored[runtime] == stored_type
    assert roi_decoder.STORED_OVAL == 2 and stored[OVAL] == 2
    assert roi_decoder.STORED_LINE == 3 and stored[LINE] == 3
    # ...and the one number the decoder rejects outright is one the encoder never writes.
    assert roi_decoder.STORED_NO_ROI not in stored.values()


@pytest.mark.parametrize("case,names", sorted(survey.REFUSED.items()))
def test_each_refused_arm_names_the_ij1_method_whose_payload_was_discarded(case, names):
    """A refusal is a measurement, not an absence.

    Each case is built from ij1's own blob for it — `_subtype_of` reads the subtype byte
    out of the reference rather than trusting the case name — so a refusal that quietly
    stopped happening fails here rather than writing a plausible wrong blob.

    The citation is matched **whole**. A first version derived a token from it by splitting
    on ":" and taking the last dotted part, which turns `RoiEncoder.java:214-222` into
    `java` — a substring every one of these messages contains, so six of the ten assertions
    were vacuous while reading as coverage.

    **The verdict moved out of the shared template with
    [#519](https://github.com/aseeber/PyFiji/issues/519)**, and this test is what made that
    necessary rather than optional. Every message used to end *"PyFiji has not built it"*,
    appended by `_refuse` to all five entries alike; that clause is **false** for
    `SUBTYPE_IMAGE` now — `ij1/image_roi.py` exists and what is missing is
    `FileSaver.serialize` — so the sentence each `_REFUSED_SUBTYPE` entry ends on is now
    the entry's own.

    **The literal here is trimmed by one word and not by the clause.** `roi_encoder`'s three
    *other* refusal paths — the sub-pixel polygon copy, the point counters and the
    `ShapeRoi` array — never went through that table and still end *"; PyFiji has not built
    it"*, so this assertion has to hold for two spellings of one verdict. Dropping the
    trailing `it` covers both and is exactly as strong: the word that stopped being true of
    all five subtypes is `not`, and `not` is still asserted here. The entry that can no
    longer say it is tested below, in both directions.
    """
    row = next(r for r in survey._rows() if r["case"] == case)
    with pytest.raises(roi_encoder.NotTranscribed) as exc:
        roi_encoder.save_as_byte_array(survey.build(row))
    assert names in str(exc.value)
    assert "PyFiji has not built" in str(exc.value)


def test_the_image_subtype_is_the_one_entry_that_cannot_say_pyfiji_has_not_built_it():
    """`SUBTYPE_IMAGE`'s refusal, which the five-case sweep above has no row for.

    [#519](https://github.com/aseeber/PyFiji/issues/519) built `ij.gui.ImageRoi` — as a
    subtype on the one `Roi` and not as a subclass, which is ADR 0007 §6 — and the
    encoder's refusal had to stop claiming the class was missing: `claim_audit`'s rule is
    that a refusal naming a class the port has is a claim the code has retired, and it went
    red on `roi_decoder`'s matching entry for exactly that.

    What is missing is one call further out, and it is the *same* call from both directions:
    `RoiEncoder.saveImageRoi` asks `ImageRoi.getSerializedImage` for the pixels, which is
    `FileSaver.serialize` — a TIFF in a byte array — and `RoiDecoder.getImageRoi` reads one
    back through `Opener.deserialize`, which is a `TiffDecoder` over a
    `ByteArrayInputStream`. `ij1/file_saver.py` has no `serialize`.

    So this is the entry that forced the verdict out of the shared template, and the
    assertion is in both directions: it says what *is* built and does not say the old words.
    """
    subject, why = roi_encoder._REFUSED_SUBTYPE[roi_decoder.SUBTYPE_IMAGE]
    assert "which PyFiji has built" in subject
    assert "which PyFiji has not built" not in subject
    assert "FileSaver.serialize" in why
    assert "getSerializedImage" in why
    # And the four others still carry the clause this one cannot.
    for other in (roi_decoder.SUBTYPE_ARROW, roi_decoder.SUBTYPE_TEXT,
                  roi_decoder.SUBTYPE_ELLIPSE, roi_decoder.SUBTYPE_ROTATED_RECT):
        assert "which PyFiji has not built" in roi_encoder._REFUSED_SUBTYPE[other][0]


def test_a_point_roi_is_refused_for_its_own_three_fields_and_not_for_its_geometry():
    """`PointRoi` decodes and does not encode, which is the asymmetry worth naming.

    `roi_decoder` builds one — its bounds come from the coordinates like the rest of the
    polygon family — and `RoiEncoder.java:229-237` writes a point type, a size and a
    counter per point that the decoder keeps none of. So the refusal is about the payload
    and the geometry is fine, which is what the message has to say.
    """
    with pytest.raises(roi_encoder.NotTranscribed, match="PointRoi"):
        roi_encoder.save_as_byte_array(Roi(4, 6, 6, 6, type=POINT, xs=(4, 9), ys=(6, 11)))


def test_a_decoded_arrow_and_a_decoded_text_roi_refuse_rather_than_becoming_plain():
    """The trap `roi_decoder`'s docstring names, closed from the writing end.

    Both report an **inherited** runtime type — an `Arrow` is a `LINE` and a `TextRoi` a
    `RECTANGLE` — so without the `subtype` mark the encoder would write each one as plain
    geometry and drop the payload silently. That is a confident wrong answer, which is the
    one thing these two modules exist not to give.
    """
    arrow = next(r for r in survey._rows() if r["case"] == "arrow")
    back = roi_decoder.decode(bytes.fromhex(arrow["hex"]))
    assert back.type == LINE and back.subtype == roi_decoder.SUBTYPE_ARROW
    with pytest.raises(roi_encoder.NotTranscribed, match="Arrow"):
        roi_encoder.save_as_byte_array(back)

    text = next(r for r in survey._rows() if r["case"] == "text")
    back2 = roi_decoder.decode(bytes.fromhex(text["hex"]))
    assert back2.type == RECTANGLE and back2.subtype == roi_decoder.SUBTYPE_TEXT
    with pytest.raises(roi_encoder.NotTranscribed, match="TextRoi"):
        roi_encoder.save_as_byte_array(back2)


def test_the_spot_boxs_corner_diameter_is_eight_and_the_plain_rectangle_is_a_different_file():
    """#96 §3 recorded `roundedRectArcSize: 0` for all 199 of the QC image's ROIs.

    It is **8**. `smFRETSpotFinder.getSpotOverlay` calls `Roi.<init>(DDDDI)` with
    `(int)(2*size)` as the fifth argument — read off the class file's constant pool — and
    ij1's own answer is the `spotbox` row of the reference.

    The control is `rect8`, the plain `Roi(int,int,int,int)` at the same place with the
    same colour. The two agree on type, on bounds and on stroke colour, and differ in
    **9 bytes across three fields** — the four sub-pixel floats, the options word and
    the arc size. (Nine and not eighteen because most of a float32 here is zero.)
    A port that built the int constructor would have produced a blob that decodes to the
    right rectangle and a `_spotf_qc_image.tif` whose digest is red for no named reason.
    """
    rows = {r["case"]: r for r in survey._rows()}
    spot, plain = rows["spotbox"], rows["rect8"]
    assert int(spot["in_corner"]) == 8 and spot["in_subpixel"] == "true"
    assert int(plain["in_corner"]) == 0 and plain["in_subpixel"] == "false"
    assert spot["in_x"] == plain["in_x"] and spot["in_w"] == plain["in_w"]
    assert spot["in_stroke"] == plain["in_stroke"] == "ff00ff00"

    a, b = bytes.fromhex(spot["hex"]), bytes.fromhex(plain["hex"])
    assert len(a) == len(b) == 128
    assert sum(1 for x, y in zip(a, b) if x != y) == 9
    differ = {i for i, (p_, q_) in enumerate(zip(a, b)) if p_ != q_}
    assert differ <= set(range(roi_decoder.XD, roi_decoder.HEIGHTD + 4)) | {
        roi_decoder.OPTIONS + 1, roi_decoder.ROUNDED_RECT_ARC_SIZE + 1}

    blob = roi_encoder.save_as_byte_array(survey.build(spot))
    assert roi_decoder._get_short(blob, roi_decoder.ROUNDED_RECT_ARC_SIZE) == 8
    assert roi_decoder._get_short(blob, roi_decoder.OPTIONS) == (
        roi_decoder.SUB_PIXEL_RESOLUTION)


def test_alpha_is_the_one_thing_answered_wrongly_and_it_is_answered_on_purpose():
    """`Color.getRGB()` goes out whole and only three bytes come back.

    So a translucent fill survives ij1's writer and not its reader, and PyFiji's `Roi`
    holds `(r, g, b)` with nowhere to put the fourth. Refusing would be the worse answer:
    the colour is not missing, one byte of it is, and declining to save an overlay because
    somebody set a 50% fill loses the whole file to save a byte.

    The `fillalpha` row is held by name in the survey rather than skipped, and this is
    what it costs — one byte, in a known place.
    """
    row = next(r for r in survey._rows() if r["case"] == "fillalpha")
    assert row["case"] in survey.HELD
    ij1 = bytes.fromhex(row["hex"])
    ours = roi_encoder.save_as_byte_array(survey.build(row))
    assert len(ours) == len(ij1)
    differ = [i for i, (x, y) in enumerate(zip(ours, ij1)) if x != y]
    assert differ == [roi_decoder.FILL_COLOR], "the alpha byte of the fill colour, alone"
    assert ij1[roi_decoder.FILL_COLOR] == 0x80 and ours[roi_decoder.FILL_COLOR] == 0xFF


def test_a_coordinate_past_32767_survives_the_short_it_does_not_fit():
    """`putShort` truncates and `_get_short`'s `-5000` re-read is what gets it back.

    A writer that range-checked here would refuse a wide image Fiji saves and reopens
    correctly, so the transcription masks to 16 bits and says nothing.
    """
    roi = Roi(40000, 40000, 1000, 1000)
    blob = roi_encoder.save_as_byte_array(roi)
    assert roi_decoder._get_short(blob, roi_decoder.LEFT) == 40000
    assert roi_decoder.decode(blob).bounds_rect() == (40000, 40000, 1000, 1000)


def test_no_roi_at_all_writes_no_tag():
    """`:66` — `None` in, `None` out, which is how `FileSaver` omits `fi.roi` entirely."""
    assert roi_encoder.save_as_byte_array(None) is None
